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
