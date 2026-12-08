import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from pathlib import Path
from uuid import UUID

from .features import SCHEMA_VERSION, Features

MODEL_PATH = Path(__file__).resolve().parents[2] / "model-artifacts" / "wait.json"
MAX_WAIT_SECONDS = 4 * 60 * 60
MIN_TRAIN = 300
MIN_EVALUATION = 100


def terms(vector: tuple[float, ...], algorithm: str) -> tuple[float, ...]:
    if algorithm == "ridge":
        return vector
    return (*vector, vector[0] / max(1, vector[1]), vector[0] * vector[4] / max(1, vector[1]),
            vector[4] / max(1, vector[1]), vector[5] ** 2 / 60)


@dataclass(frozen=True)
class WaitModel:
    metadata: dict
    weights: tuple[float, ...]
    intercept: float
    minimum: tuple[float, ...]
    maximum: tuple[float, ...]

    def predict(self, features: Features) -> int | None:
        vector = features.vector()
        if (features.baseline_seconds is None or features.operating == 0 or
                any(not low <= value <= high for value, low, high in zip(vector, self.minimum, self.maximum, strict=True))):
            return None
        try:
            value = self.intercept + sum(
                weight * item for weight, item in zip(self.weights, terms(vector, self.metadata["algorithm"]), strict=True)
            )
            return round(value) if isfinite(value) and 0 <= value <= MAX_WAIT_SECONDS else None
        except (ValueError, ArithmeticError, KeyError):
            return None


def load_model(path: Path = MODEL_PATH) -> WaitModel | None:
    try:
        with path.open("rb") as source:
            data = source.read(65_537)
        if len(data) > 65_536:
            return None
        artifact = json.loads(data)
        metadata = artifact["metadata"]
        trained = datetime.fromisoformat(metadata["trained_at"])
        algorithm = metadata["algorithm"]
        metrics = metadata["test"]
        baseline = metrics["baseline"]
        selected = metrics[algorithm]
        if (metadata["feature_schema"] != SCHEMA_VERSION or metadata["source"] != "synthetic"
                or metadata["accepted"] is not True or algorithm not in {"ridge", "ridge_interactions"}
                or metadata["counts"]["train"] < MIN_TRAIN or metadata["counts"]["test"] < MIN_EVALUATION
                or not passes_gate(baseline, selected)
                or not passes_scope(metadata)
                or datetime.now(UTC) - trained > timedelta(days=180) or trained > datetime.now(UTC)
                or not isinstance(metadata["version"], str) or not 1 <= len(metadata["version"]) <= 80):
            return None
        weights = tuple(float(x) for x in artifact["weights"])
        lower, upper = (tuple(float(x) for x in artifact[key]) for key in ("minimum", "maximum"))
        intercept = float(artifact["intercept"])
        if (len(weights) != len(terms((0,) * 6, algorithm)) or len(lower) != 6 or len(upper) != 6
                or not all(isfinite(x) for x in (*weights, *lower, *upper, intercept))
                or any(a > b for a, b in zip(lower, upper, strict=True))):
            return None
        return WaitModel(metadata, weights, intercept, lower, upper)
    except (OSError, ValueError, TypeError, OverflowError, AttributeError, KeyError):
        return None


def passes_gate(baseline: dict, candidate: dict) -> bool:
    keys = ("mae_min", "rmse_min", "bias_min")
    if not all(isinstance(group[key], (int, float)) and isfinite(group[key])
               for group in (baseline, candidate) for key in keys):
        return False
    return (baseline["mae_min"] > 0 and 0 <= candidate["mae_min"] <= 0.95 * baseline["mae_min"]
            and 0 <= candidate["rmse_min"] <= baseline["rmse_min"]
            and abs(candidate["bias_min"]) <= 2)


def passes_scope(metadata: dict) -> bool:
    coverage = metadata["prediction_coverage"]
    return (0.75 <= coverage <= 1 and all(
        group["n"] < MIN_EVALUATION or group["model"]["mae_min"] <= max(
            1.25 * group["baseline"]["mae_min"], group["baseline"]["mae_min"] + 0.5,
        )
        for group in metadata["slices"].values()
    ))


@dataclass(frozen=True)
class PredictionService:
    model: WaitModel | None = None
    demo_organization: UUID | None = None

    def estimate(self, organization: UUID, features: Features) -> tuple[int | None, str | None]:
        if self.model is None or self.demo_organization != organization:
            return None, None
        try:
            seconds = self.model.predict(features)
            if seconds is not None and isfinite(seconds) and 0 <= seconds <= MAX_WAIT_SECONDS:
                return seconds, self.model.metadata["version"]
        except Exception:
            # Advisory inference must never prevent a queue operation.
            pass
        return None, None
