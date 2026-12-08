from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.prediction.features import Features
from app.prediction.model import PredictionService, WaitModel, passes_gate
from app.prediction.training import generate, partition, train, validate


def test_generator_is_deterministic_and_labels_do_not_cross_cutoffs():
    dataset = generate(44, 60)
    assert dataset == generate(44, 60)
    rows = validate(dataset)
    training, validation, test = partition(rows)
    assert max(row["called"] for row in training) < min(row["observed"] for row in validation)
    assert max(row["called"] for row in validation) < min(row["observed"] for row in test)
    with pytest.raises(ValueError, match="Insufficient"):
        train(dataset)
    dataset["rows"].append(dataset["rows"][0])
    with pytest.raises(ValueError, match="once"):
        validate(dataset)


def test_prediction_falls_back_outside_scope_and_for_invalid_outputs():
    organization = uuid4()
    model = WaitModel({"version": "fixture", "algorithm": "ridge"}, (0,) * 6, 95, (0,) * 6, (50,) * 6)
    service = PredictionService(model, organization)
    features = Features(0, 1, 1, 8, 8, 0)
    assert service.estimate(organization, features) == (95, "fixture")
    assert service.estimate(uuid4(), features) == (None, None)
    assert service.estimate(organization, replace(features, baseline_seconds=None)) == (None, None)
    assert service.estimate(organization, replace(features, operating=0)) == (None, None)
    assert service.estimate(organization, replace(features, ahead=51)) == (None, None)
    for value in (-1, float("nan"), float("inf"), 100_000):
        assert replace(model, intercept=value).predict(features) is None


def test_training_reproducibility_and_quality_gate():
    dataset = generate(3018, 350, "quiet")
    first = train(dataset)
    second = train(dataset)
    assert first["weights"] == second["weights"]
    assert first["metadata"]["test"] == second["metadata"]["test"]
    assert datetime.fromisoformat(first["metadata"]["trained_at"]).tzinfo == UTC
    baseline = {"mae_min": 5, "rmse_min": 6, "bias_min": 0}
    assert passes_gate(baseline, {"mae_min": 4.5, "rmse_min": 5.5, "bias_min": 0})
    assert not passes_gate(baseline, {"mae_min": 4.9, "rmse_min": 5.5, "bias_min": 0})


def test_comparative_metrics_pair_coverage():
    from app.prediction.training import comparative_metrics

    rows = [{"target": 60, "features": {"baseline_seconds": 120}},
            {"target": 180, "features": {"baseline_seconds": 0}}]
    result = comparative_metrics(rows, [60, None])
    assert result["coverage"] == 0.5
    assert result["ml_only"]["mae_min"] == 0
    assert result["baseline_on_covered"]["mae_min"] == 1
    assert result["fallback_inclusive"]["mae_min"] == 1.5
    assert result["baseline_all"]["mae_min"] == 2


def test_local_model_gate_uses_effective_postgresql_host():
    from app.persistence.database import is_loopback_dsn

    assert is_loopback_dsn("postgresql://user@127.0.0.1/test")
    assert not is_loopback_dsn("postgresql://user@127.0.0.1/test?host=remote.example")
    assert not is_loopback_dsn("postgresql://user@127.0.0.1/test?hostaddr=192.0.2.4")
    assert not is_loopback_dsn("postgresql://user@127.0.0.1/test?service=remote")


def test_model_artifact_validation_and_inference_failure(tmp_path, monkeypatch):
    import json
    from datetime import timedelta

    from app.prediction.model import load_model

    artifact = train(generate(3018, 900, "quiet"))
    path = tmp_path / "wait.json"
    assert load_model(path) is None
    path.write_text("{", encoding="utf-8")
    assert load_model(path) is None
    path.write_text(json.dumps(artifact), encoding="utf-8")
    model = load_model(path)
    assert model is not None
    for override in (
        {"accepted": False}, {"feature_schema": 999}, {"source": "observed"},
        {"trained_at": (datetime.now(UTC) - timedelta(days=181)).isoformat()},
    ):
        path.write_text(json.dumps({**artifact, "metadata": {**artifact["metadata"], **override}}), encoding="utf-8")
        assert load_model(path) is None

    def broken(*args):
        raise RuntimeError("inference failed")

    monkeypatch.setattr(WaitModel, "predict", broken)
    organization = uuid4()
    assert PredictionService(model, organization).estimate(organization, Features(0, 1, 1, 8, 8, 0)) == (None, None)
