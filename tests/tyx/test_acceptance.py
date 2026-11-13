"""TYX 待完成函数的验收测试：函数未实现时显示为“跳过”，实现后自动生效。"""

import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from flightdelay.evaluation.errors import slice_metrics
from flightdelay.evaluation.threshold import choose_threshold, expected_cost
from flightdelay.evaluation.uncertainty import bootstrap_ci, bootstrap_table


def _test_rows(predictions, model="signal"):
    rows = predictions[(predictions["model"] == model) & (predictions["split"] == "test")]
    return rows["y_true"].to_numpy(), rows["y_prob"].to_numpy()


def test_bootstrap_ci_is_reproducible_and_contains_the_estimate(predictions_small):
    y_true, y_prob = _test_rows(predictions_small)
    low, high = bootstrap_ci(y_true, y_prob)
    assert (low, high) == bootstrap_ci(y_true, y_prob)
    assert low < average_precision_score(y_true, y_prob) < high
    assert 0 <= low and high <= 1


def test_bootstrap_ci_accepts_other_metrics_and_levels(predictions_small):
    y_true, y_prob = _test_rows(predictions_small)
    low, high = bootstrap_ci(y_true, y_prob, metric=roc_auc_score)
    assert low < roc_auc_score(y_true, y_prob) < high
    narrow = bootstrap_ci(y_true, y_prob, level=0.5)
    wide = bootstrap_ci(y_true, y_prob, level=0.95)
    assert wide[0] < narrow[0] < narrow[1] < wide[1]


def test_bootstrap_ci_is_wider_with_fewer_flights(predictions_small):
    y_true, y_prob = _test_rows(predictions_small)
    width = lambda interval: interval[1] - interval[0]
    assert width(bootstrap_ci(y_true[:60], y_prob[:60])) > width(bootstrap_ci(y_true, y_prob))


def test_bootstrap_table(predictions_small):
    table = bootstrap_table(predictions_small, n_boot=50)
    assert list(table.columns) == ["model", "split", "pr_auc", "ci_low", "ci_high"]
    assert len(table) == 4
    assert (table["ci_low"] <= table["ci_high"]).all()


def test_expected_cost_exact_values():
    y_true, y_prob = [1, 1, 0, 0], [0.9, 0.3, 0.6, 0.1]
    # 阈值 0.5：漏报 1 个（0.3）、误报 1 个（0.6）
    assert expected_cost(y_true, y_prob, 0.5, cost_fn=5.0, cost_fp=1.0) == pytest.approx(6 / 4)
    assert expected_cost(y_true, y_prob, 0.2, cost_fn=5.0, cost_fp=1.0) == pytest.approx(1 / 4)
    assert expected_cost(y_true, y_prob, 0.6, cost_fn=5.0, cost_fp=1.0) == pytest.approx(6 / 4)  # 0.6 >= 0.6 算预测延误


def test_choose_threshold_separable_case():
    threshold = choose_threshold([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    assert threshold == pytest.approx(0.21)  # 0.21–0.80 代价都是 0，取最小的


def test_choose_threshold_falls_as_misses_get_costlier(predictions_small):
    rows = predictions_small[(predictions_small["model"] == "signal") & (predictions_small["split"] == "valid")]
    y_true, y_prob = rows["y_true"].to_numpy(), rows["y_prob"].to_numpy()
    cheap, costly = choose_threshold(y_true, y_prob, cost_fn=1.0), choose_threshold(y_true, y_prob, cost_fn=10.0)
    assert 0.01 <= costly <= cheap <= 0.99
    assert costly < cheap
    for threshold in (0.05, 0.5, 0.95):
        assert expected_cost(y_true, y_prob, costly, cost_fn=10.0) <= expected_cost(y_true, y_prob, threshold, cost_fn=10.0)


def test_slice_metrics_exact_values(clean_small):
    clean = clean_small.head(5).copy()
    clean["carrier"] = ["AA", "AA", "AA", "DL", "DL"]
    ids = clean["flight_id"].tolist()
    predictions = pd.DataFrame(
        {
            "flight_id": ids + ids[:1],
            "model": ["m"] * 5 + ["other"],
            "split": ["test"] * 6,
            "y_true": [1, 1, 0, 0, 0, 1],
            "y_prob": [0.8, 0.2, 0.6, 0.1, 0.3, 0.0],
        }
    )
    table = slice_metrics(predictions, clean, "carrier", model="m")
    assert list(table.columns) == ["carrier", "n", "base_rate", "mean_prob", "precision", "recall"]
    assert table["carrier"].tolist() == ["AA", "DL"]
    assert table["n"].tolist() == [3, 2]
    assert table["base_rate"].tolist() == pytest.approx([2 / 3, 0.0])
    assert table["mean_prob"].tolist() == pytest.approx([1.6 / 3, 0.2])
    assert table["precision"].tolist() == pytest.approx([0.5, 0.0])
    assert table["recall"].tolist() == pytest.approx([0.5, 0.0])


def test_slice_metrics_covers_the_chosen_rows_only(predictions_small, clean_small):
    table = slice_metrics(predictions_small, clean_small, "origin", model="signal", split="valid")
    chosen = predictions_small[(predictions_small["model"] == "signal") & (predictions_small["split"] == "valid")]
    assert table["n"].sum() == len(chosen)
    assert table["n"].is_monotonic_decreasing
