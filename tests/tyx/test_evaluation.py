import math

import pandas as pd
import pytest

from flightdelay.evaluation.metrics import score, score_predictions
from flightdelay.evaluation.split import assign_split


def test_split_boundaries_are_inclusive():
    dates = pd.Series(pd.to_datetime(["2024-07-01", "2025-04-30", "2025-05-01", "2025-05-31", "2025-06-01"]))
    assert assign_split(dates).tolist() == ["train", "train", "valid", "valid", "test"]


def test_split_keeps_index_and_time_order(clean_small):
    split = assign_split(clean_small["flight_date"])
    assert split.index.equals(clean_small.index)
    latest = clean_small.groupby(split)["flight_date"].max()
    earliest = clean_small.groupby(split)["flight_date"].min()
    assert latest["train"] < earliest["valid"] <= latest["valid"] < earliest["test"]


def test_split_rejects_reversed_dates():
    with pytest.raises(ValueError):
        assign_split(pd.Series(pd.to_datetime(["2025-06-01"])), "2025-06-25", "2025-06-20")


def test_score_perfect_ranking():
    result = score([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    assert result["pr_auc"] == 1.0 and result["roc_auc"] == 1.0
    assert result["precision"] == 1.0 and result["recall"] == 1.0
    assert result["base_rate"] == 0.5 and result["n"] == 4


def test_score_constant_prediction_equals_base_rate():
    result = score([0, 0, 0, 1], [0.25] * 4)
    assert result["pr_auc"] == pytest.approx(0.25)
    assert result["roc_auc"] == pytest.approx(0.5)
    assert result["recall"] == 0.0 and result["f1"] == 0.0


def test_score_single_class_gives_nan_ranking_metrics():
    result = score([0, 0, 0], [0.1, 0.2, 0.3])
    assert math.isnan(result["pr_auc"]) and math.isnan(result["roc_auc"])
    assert result["brier"] == pytest.approx((0.01 + 0.04 + 0.09) / 3)


def test_score_predictions_one_row_per_model_and_split(predictions_small):
    metrics = score_predictions(predictions_small).set_index(["model", "split"])
    assert len(metrics) == 4
    assert metrics.loc[("signal", "test"), "pr_auc"] > metrics.loc[("prior", "test"), "pr_auc"]
    assert metrics.loc[("prior", "test"), "pr_auc"] == pytest.approx(metrics.loc[("prior", "test"), "base_rate"])


def test_score_reports_accuracy_next_to_the_trivial_baseline():
    result = score([0, 0, 0, 1], [0.1, 0.6, 0.2, 0.9])
    assert result["accuracy"] == 0.75
    assert result["majority_accuracy"] == 0.75  # 全猜“准点”也是 0.75，所以这个准确率说明不了什么
