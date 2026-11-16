import pandas as pd
import pytest

from flightdelay.evaluation.calibration import calibration_validation_table
from flightdelay.evaluation.errors import failure_cases
from flightdelay.evaluation.threshold import cost_sensitivity_table, decision_metrics
from flightdelay.evaluation.uncertainty import day_bootstrap_ci, paired_pr_auc_ci


def _paired_data():
    clean = pd.DataFrame(
        {
            "flight_id": [1, 2, 3, 4, 5, 6, 7, 8],
            "flight_date": pd.to_datetime(["2025-05-01"] * 4 + ["2025-05-05"] * 4),
        }
    )
    predictions = pd.DataFrame(
        {
            "flight_id": [1, 2, 3, 4, 5, 6, 7, 8] * 2,
            "model": ["a"] * 8 + ["b"] * 8,
            "split": ["valid"] * 16,
            "y_true": [1, 0, 1, 0, 0, 1, 0, 1] * 2,
            "y_prob": [0.9, 0.8, 0.7, 0.6, 0.4, 0.3, 0.2, 0.1]
            + [0.8, 0.9, 0.6, 0.7, 0.3, 0.4, 0.1, 0.2],
        }
    )
    return predictions, clean


def test_day_bootstrap_repeats_all_rows_for_repeated_days():
    actual = [1, 0, 1, 1, 0]
    probability = [0.9, 0.8, 0.2, 0.7, 0.1]
    dates = pd.to_datetime(["2025-05-01"] * 3 + ["2025-05-05"] * 2)

    observed_sizes = set()

    def row_count(sampled_actual, sampled_probability):
        observed_sizes.add(len(sampled_actual))
        return float(len(sampled_actual))

    interval = day_bootstrap_ci(actual, probability, dates, metric=row_count, n_boot=80, seed=7)

    assert observed_sizes == {4, 5, 6}
    assert interval == day_bootstrap_ci(actual, probability, dates, metric=row_count, n_boot=80, seed=7)


def test_day_bootstrap_rejects_mismatched_lengths():
    with pytest.raises(ValueError, match="长度"):
        day_bootstrap_ci([0, 1], [0.1], pd.to_datetime(["2025-05-01", "2025-05-05"]))


def test_paired_pr_auc_is_independent_of_prediction_row_order():
    predictions, clean = _paired_data()
    expected = paired_pr_auc_ci(predictions, clean, "a", "b", "valid", n_boot=100, seed=11)

    shuffled = predictions.sample(frac=1, random_state=5)
    actual = paired_pr_auc_ci(shuffled, clean, "a", "b", "valid", n_boot=100, seed=11)

    assert actual == expected


def test_paired_pr_auc_rejects_a_missing_flight():
    predictions, clean = _paired_data()
    predictions = predictions.drop(predictions.query("model == 'b' and flight_id == 8").index)

    with pytest.raises(ValueError, match="缺少配对"):
        paired_pr_auc_ci(predictions, clean, "a", "b", "valid", n_boot=20)


def _validation_and_test_predictions():
    valid_dates = pd.to_datetime([f"2025-05-{day:02d}" for day in (1, 4, 7, 10, 13, 16, 19, 22)])
    clean = pd.DataFrame(
        {
            "flight_id": list(range(32)) + [100, 101, 102, 103],
            "flight_date": list(valid_dates.repeat(4)) + [pd.Timestamp("2025-06-01")] * 4,
        }
    )
    labels = [0, 0, 1, 1] * 8
    probabilities = [0.1, 0.3, 0.6, 0.8] * 8
    valid = pd.DataFrame(
        {
            "flight_id": list(range(32)),
            "model": "signal",
            "split": "valid",
            "y_true": labels,
            "y_prob": probabilities,
        }
    )
    test = pd.DataFrame(
        {
            "flight_id": [100, 101, 102, 103],
            "model": "signal",
            "split": "test",
            "y_true": [0, 1, 0, 1],
            "y_prob": [0.2, 0.7, 0.4, 0.8],
        }
    )
    return pd.concat([valid, test], ignore_index=True), clean


def test_cost_thresholds_do_not_depend_on_test_labels():
    predictions, _ = _validation_and_test_predictions()
    changed = predictions.copy()
    changed.loc[changed["split"] == "test", "y_true"] = 1 - changed.loc[
        changed["split"] == "test", "y_true"
    ]

    original_table = cost_sensitivity_table(predictions)
    changed_table = cost_sensitivity_table(changed)
    original_thresholds = original_table.query("split == 'test'")["threshold"].tolist()
    changed_thresholds = changed_table.query("split == 'test'")["threshold"].tolist()

    assert original_thresholds == changed_thresholds
    assert set(original_table["cost_fn"]) == {1.0, 2.0, 5.0, 10.0}
    assert {"always-alert", "never-alert"}.issubset(set(original_table["strategy"]))


def test_decision_metrics_defines_zero_denominators_as_zero():
    result = decision_metrics([1, 0], [0.1, 0.2], 0.5, 5.0, 1.0)

    assert result["alerts_per_1000"] == 0
    assert result["precision"] == 0
    assert result["recall"] == 0


def test_calibration_diagnostic_uses_only_may_rows():
    predictions, clean = _validation_and_test_predictions()
    changed = predictions.copy()
    changed.loc[changed["split"] == "test", "y_true"] = 1 - changed.loc[
        changed["split"] == "test", "y_true"
    ]

    original = calibration_validation_table(predictions, clean, "signal")
    after_june_change = calibration_validation_table(changed, clean, "signal")

    pd.testing.assert_frame_equal(original, after_june_change)
    assert original["method"].tolist() == ["raw", "isotonic", "sigmoid"]
    assert original.loc[0, "fit_date_end"] < original.loc[0, "evaluation_date_start"]


def test_failure_cases_use_fixed_id_order_and_t_minus_120(clean_small, features_small):
    clean = clean_small.head(8).copy()
    features = features_small.head(8).copy()
    ids = clean["flight_id"].tolist()
    predictions = pd.DataFrame(
        {
            "flight_id": ids,
            "model": "signal",
            "split": "valid",
            "y_true": [0, 0, 0, 1, 1, 1, 0, 1],
            "y_prob": [0.8, 0.7, 0.6, 0.1, 0.2, 0.3, 0.1, 0.9],
        }
    )

    cases = failure_cases(predictions, clean, features, "signal", 0.5)

    assert cases.query("error_type == 'false_positive'")["flight_id"].tolist() == ids[:3]
    assert cases.query("error_type == 'false_negative'")["flight_id"].tolist() == ids[3:6]
    scheduled_departures = clean.set_index("flight_id")["crs_dep_ts"]
    expected_times = cases["flight_id"].map(scheduled_departures) - pd.Timedelta(minutes=120)
    assert cases["prediction_time_t_minus_120"].tolist() == expected_times.tolist()
    assert "arr_delay" not in cases.columns