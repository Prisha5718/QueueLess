"""Reproducible, dependency-free Ridge training for portable numeric JSON artifacts."""
import argparse
import hashlib
import json
import platform
import random
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from math import ceil, isfinite, sqrt
from pathlib import Path
from statistics import mean, median
from uuid import UUID, uuid5

from ..engine.catalog import catalog_id
from ..engine.models import Branch, Counter, CounterAction, CounterStatus, Organization, Service, ServiceAction, Status
from ..engine.service import QueueEngine
from ..engine.storage import MemoryStore
from .features import SCHEMA_VERSION, Features, capture
from .model import MIN_EVALUATION, MIN_TRAIN, MODEL_PATH, WaitModel, passes_gate, passes_scope, terms

CANDIDATES = ("ridge", "ridge_interactions")


def generate(seed: int, arrivals: int, profile: str = "mixed") -> dict:
    rng = random.Random(seed)
    start = datetime(2025, 1, 6, tzinfo=UTC)
    rows = []
    for scenario, (minutes, counter_count) in enumerate(((4, 2), (7, 3), (11, 3), (14, 4))):
        name = f"fictional-{scenario}"
        org = catalog_id(name)
        branch = uuid5(org, "branch")
        service = uuid5(org, "service")
        counters = [uuid5(org, f"desk-{i}") for i in range(counter_count)]
        now = start
        engine = QueueEngine(MemoryStore(
            (Organization(org, name),), (Branch(branch, org, name),),
            (Service(service, branch, name, "SIM", minutes),),
            tuple(Counter(counter, branch, f"Desk {i}", (service,)) for i, counter in enumerate(counters)),
        ), clock=lambda: now)
        events = []
        serial = 0

        def schedule(at, action, value):
            nonlocal serial
            serial += 1
            heappush(events, (at, serial, action, value))

        at = rng.uniform(0, 300)
        for i in range(arrivals):
            peak = int(at // 3600) % 4 in (1, 2)
            spacing = 2.8 if profile == "quiet" else (0.68 if peak else 1.8)
            at += rng.expovariate(1 / (minutes * 60 / counter_count * spacing))
            schedule(at, "arrive", i)
        schedule(600, "rotate", None)
        samples = {}
        last_arrival = at
        while events:
            at, _, action, value = heappop(events)
            now = start + timedelta(seconds=at)
            if action == "arrive":
                features = capture(engine, service)
                token = engine.join(service, uuid5(org, f"visitor-{value}")).token
                samples[token.id] = (features, at, f"{scenario}-{value}")
                if rng.random() < 0.11:
                    schedule(at + rng.uniform(90, 850), "cancel", token.id)
            elif action == "cancel":
                if engine.token(value).token.status == Status.WAITING:
                    engine.cancel(value)
            elif action == "rotate":
                desk, _ = engine.counter(counters[-1])
                if desk.status == CounterStatus.AVAILABLE:
                    engine.change_counter(desk.id, CounterAction.PAUSE)
                    schedule(at + rng.uniform(100, 700), "resume", desk.id)
                if at < last_arrival:
                    schedule(at + rng.uniform(840, 2400), "rotate", None)
            elif action == "resume":
                engine.change_counter(value, CounterAction.RESUME)
            elif action == "call":
                desk, _ = engine.counter(value)
                if desk.status == CounterStatus.AVAILABLE:
                    called = engine.call_next(value, service)
                    if called:
                        token = called.token
                        features, observed, key = samples[token.id]
                        rows.append({
                            "id": key, "scenario": name, "observed": observed, "called": at,
                            "features": features.record(), "target": at - observed,
                        })
                        if rng.random() < 0.07:
                            schedule(at + rng.uniform(20, 85), "no-show", (value, token.id))
                        else:
                            schedule(at + rng.uniform(10, 80), "start", (value, token.id))
            elif action == "start":
                engine.serve(*value, ServiceAction.START)
                schedule(at + max(20, rng.lognormvariate(0, 0.42) * minutes * 60), "complete", value)
            else:
                engine.serve(*value, ServiceAction(action))
            if action not in {"call", "start"} and engine.store.waiting[service]:
                for desk in counters:
                    if engine.counter(desk)[0].status == CounterStatus.AVAILABLE:
                        # Human dispatch incurs variable delay not described by the idle-counter baseline.
                        delay_bounds = (90, 150) if profile == "quiet" else (30, 120)
                        schedule(at + rng.uniform(*delay_bounds), "call", desk)
    return {"source": "synthetic", "feature_schema": SCHEMA_VERSION, "seed": seed, "profile": profile,
            "rows": sorted(rows, key=lambda row: (row["observed"], row["id"]))}


def validate(dataset: dict) -> list[dict]:
    if dataset["feature_schema"] != SCHEMA_VERSION or dataset["source"] not in {"synthetic", "observed"}:
        raise ValueError("Unknown dataset schema or provenance.")
    rows = sorted(dataset["rows"], key=lambda row: (row["observed"], row["id"]))
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Each token may appear only once.")
    eligible = []
    for row in rows:
        features = Features(**row["features"])
        target = row["target"]
        if (not all(isfinite(value) and value >= 0 for value in (*features.vector(), target, row["observed"], row["called"]))
                or features.available > features.operating or features.configured_minutes < 1
                or abs(row["called"] - row["observed"] - target) > 0.001):
            raise ValueError("Invalid prediction feature or target.")
        if features.baseline_seconds is not None and features.operating:
            eligible.append(row)
    return eligible


def partition(rows: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    first = rows[int(len(rows) * 0.6)]["observed"]
    second = rows[int(len(rows) * 0.8)]["observed"]
    return (
        [row for row in rows if row["observed"] < first and row["called"] < first],
        [row for row in rows if first <= row["observed"] < second and row["called"] < second],
        [row for row in rows if row["observed"] >= second],
    )


def solve(matrix: list[list[float]], values: list[float]) -> tuple[float, ...]:
    augmented = [row + [value] for row, value in zip(matrix, values, strict=True)]
    size = len(values)
    for i in range(size):
        pivot = max(range(i, size), key=lambda j: abs(augmented[j][i]))
        augmented[i], augmented[pivot] = augmented[pivot], augmented[i]
        scale = augmented[i][i]
        augmented[i] = [value / scale for value in augmented[i]]
        for j in range(size):
            if j != i:
                factor = augmented[j][i]
                augmented[j] = [a - factor * b for a, b in zip(augmented[j], augmented[i], strict=True)]
    return tuple(row[-1] for row in augmented)


def fit(rows: list[dict], algorithm: str, penalty: float) -> tuple[tuple[float, ...], float]:
    vectors = [terms(Features(**row["features"]).vector(), algorithm) for row in rows]
    columns = list(zip(*vectors, strict=True))
    centers = [mean(column) for column in columns]
    scales = [sqrt(mean((value - center) ** 2 for value in column)) or 1 for column, center in zip(columns, centers)]
    standardized = [[(value - center) / scale for value in column]
                    for column, center, scale in zip(columns, centers, scales)]
    labels = [row["target"] for row in rows]
    label_center = mean(labels)
    centered = [value - label_center for value in labels]
    matrix = [[sum(x * y for x, y in zip(left, right)) + (penalty if i == j else 0)
               for j, right in enumerate(standardized)] for i, left in enumerate(standardized)]
    solution = solve(matrix, [sum(x * y for x, y in zip(column, centered)) for column in standardized])
    weights = tuple(value / scale for value, scale in zip(solution, scales))
    return weights, label_center - sum(w * center for w, center in zip(weights, centers))


def predictions(rows: list[dict], model: WaitModel) -> list[int | None]:
    return [model.predict(Features(**row["features"])) for row in rows]


def baseline(rows) -> list[int]:
    return [row["features"]["baseline_seconds"] for row in rows]


def comparative_metrics(rows, estimates) -> dict:
    baseline_values = baseline(rows)
    covered = [(row, estimate) for row, estimate in zip(rows, estimates, strict=True) if estimate is not None]
    covered_rows = [row for row, _ in covered]
    forecasts = [standard if estimate is None else estimate
                 for standard, estimate in zip(baseline_values, estimates, strict=True)]
    return {
        "n": len(rows),
        "covered": len(covered),
        "coverage": len(covered) / len(rows),
        "ml_only": metrics(covered_rows, [estimate for _, estimate in covered]) if covered else None,
        "baseline_on_covered": metrics(covered_rows, baseline(covered_rows)) if covered else None,
        "fallback_inclusive": metrics(rows, forecasts),
        "baseline_all": metrics(rows, baseline_values),
    }


def metrics(rows: list[dict], estimates: list[float]) -> dict:
    signed = [(estimate - row["target"]) / 60 for row, estimate in zip(rows, estimates, strict=True)]
    absolute = sorted(abs(value) for value in signed)
    return {
        "mae_min": mean(absolute), "rmse_min": sqrt(mean(value * value for value in signed)),
        "median_abs_min": median(absolute), "p90_abs_min": absolute[ceil(0.9 * len(absolute)) - 1],
        "bias_min": mean(signed),
    }


def train(dataset: dict) -> dict:
    rows = validate(dataset)
    if len(rows) < MIN_TRAIN + 2 * MIN_EVALUATION:
        raise ValueError("Insufficient eligible observations.")
    training, validation, test = partition(rows)
    if len(training) < MIN_TRAIN or min(len(validation), len(test)) < MIN_EVALUATION:
        raise ValueError("Insufficient observations after chronological label embargo.")
    fitted = {}
    validation_metrics = {}
    test_metrics = {"baseline": metrics(test, baseline(test))}
    vectors = list(zip(*(Features(**row["features"]).vector() for row in training), strict=True))
    lower, upper = tuple(map(min, vectors)), tuple(map(max, vectors))
    for algorithm in CANDIDATES:
        candidates = [WaitModel({"algorithm": algorithm}, *fit(training, algorithm, penalty), lower, upper)
                      for penalty in (1, 10, 100)]
        scored = [(comparative_metrics(validation, predictions(validation, model))["fallback_inclusive"], model) for model in candidates]
        validation_metrics[algorithm], fitted[algorithm] = min(scored, key=lambda value: value[0]["mae_min"])
    selected = min(CANDIDATES, key=lambda candidate: validation_metrics[candidate]["mae_min"])
    comparisons = {}
    for algorithm in CANDIDATES:
        comparisons[algorithm] = comparative_metrics(test, predictions(test, fitted[algorithm]))
        test_metrics[algorithm] = comparisons[algorithm]["fallback_inclusive"]
    forecasts = predictions(test, fitted[selected])
    coverage = comparisons[selected]["coverage"]
    slices = {}
    for label, include in {
        "short": lambda row: row["features"]["ahead"] <= 2,
        "long": lambda row: row["features"]["ahead"] > 2,
        **{name: lambda row, name=name: row["scenario"] == name for name in sorted({r["scenario"] for r in test})},
    }.items():
        subset = [(row, value) for row, value in zip(test, forecasts) if include(row)]
        if subset:
            examples, values = zip(*subset)
            comparison = comparative_metrics(examples, values)
            slices[label] = {**comparison, "model": comparison["fallback_inclusive"],
                             "baseline": comparison["baseline_all"]}
    model = fitted[selected]
    stamp = hashlib.sha256(json.dumps(dataset, sort_keys=True).encode()).hexdigest()[:12]
    metadata = {
        "version": f"wait-{selected}-{stamp}", "algorithm": selected, "source": dataset["source"],
        "feature_schema": SCHEMA_VERSION, "profile": dataset.get("profile"), "trained_at": datetime.now(UTC).isoformat(),
        "counts": {"total": len(dataset["rows"]), "eligible": len(rows), "train": len(training),
                   "validation": len(validation), "test": len(test)},
        "test": test_metrics, "test_populations": comparisons, "validation": validation_metrics, "slices": slices,
        "prediction_coverage": coverage, "python": platform.python_version(),
    }
    metadata["accepted"] = passes_gate(test_metrics["baseline"], test_metrics[selected]) and passes_scope(metadata)
    return {
        "metadata": metadata, "weights": model.weights, "intercept": model.intercept,
        "minimum": lower, "maximum": upper,
    }


def export_local(organization: UUID, limit: int) -> dict:
    from ..main import Settings
    from ..persistence.database import Database, is_loopback_dsn

    settings = Settings()
    dsn = settings.database_url.get_secret_value()
    if not is_loopback_dsn(dsn):
        raise ValueError("Export requires an authorized database on loopback.")
    with Database(dsn).transaction() as conn:
        rows = conn.execute(
            """SELECT t.id, extract(epoch FROM t.created_at)::float8 AS observed,
                      extract(epoch FROM t.called_at)::float8 AS called,
                      extract(epoch FROM t.called_at - t.created_at)::float8 AS target, o.features
               FROM wait_observations o JOIN tokens t ON t.id=o.token_id
               JOIN organizations org ON org.id=t.organization_id AND NOT org.is_demo
               WHERE t.organization_id=%s AND o.schema_version=%s AND t.called_at >= t.created_at
               ORDER BY t.created_at DESC, t.id LIMIT %s""", (organization, SCHEMA_VERSION, limit),
        ).fetchall()
    for row in rows:
        row["id"] = hashlib.sha256(row["id"].bytes).hexdigest()
        row["scenario"] = "local_observed"
    return {"source": "observed", "feature_schema": SCHEMA_VERSION, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    simulate = commands.add_parser("generate")
    simulate.add_argument("output", type=Path)
    simulate.add_argument("--seed", type=int, default=2026)
    simulate.add_argument("--profile", choices=("mixed", "quiet"), default="mixed")
    simulate.add_argument("--arrivals", type=int, default=900, help="scheduled arrivals per fictional organization")
    export = commands.add_parser("export-local")
    export.add_argument("organization", type=UUID)
    export.add_argument("output", type=Path)
    export.add_argument("--limit", type=int, default=10_000)
    fit_command = commands.add_parser("train")
    fit_command.add_argument("dataset", type=Path)
    fit_command.add_argument("--output", type=Path, default=MODEL_PATH)
    args = parser.parse_args()
    if args.command == "generate":
        if not 1 <= args.arrivals <= 10_000:
            parser.error("arrivals must be between 1 and 10000")
        result = generate(args.seed, args.arrivals, args.profile)
    elif args.command == "export-local":
        if not 1 <= args.limit <= 100_000:
            parser.error("limit must be between 1 and 100000")
        result = export_local(args.organization, args.limit)
    else:
        result = train(json.loads(args.dataset.read_text(encoding="utf-8")))
        print(json.dumps(result["metadata"], indent=2))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
