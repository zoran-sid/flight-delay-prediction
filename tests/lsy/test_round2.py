import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from flightdelay.models.calibrate import calibrate
from flightdelay.models.round2 import (
    _feature_frame,
    _evaluate,
    candidate_validation,
    temporal_backtest,
)


def _make_model(**params):
    return LogisticRegression(max_iter=300, random_state=6163, **params)


def test_round2_protocol_ignores_changed_test_rows(features_small):
    baseline = features_small.copy()
    changed = baseline.copy()
    test = pd.to_datetime(changed["flight_date"]) > pd.Timestamp("2025-05-31")
    changed.loc[test, "is_delayed"] = 1 - changed.loc[test, "is_delayed"]
    changed.loc[test, "distance"] = 0.0
    left = _feature_frame(baseline)
    right = _feature_frame(changed)
    assert left.equals(right)


def test_round2_protocol_does_not_validate_excluded_test_values(features_small):
    changed = features_small.copy()
    test = pd.to_datetime(changed["flight_date"]) > pd.Timestamp("2025-05-31")
    changed.loc[test, "distance"] = np.inf
    changed.loc[test, "is_delayed"] = 9
    pd.testing.assert_frame_equal(_feature_frame(features_small), _feature_frame(changed))


def test_round2_evaluation_handles_non_contiguous_input_index(features_small):
    features = features_small.iloc[::3].copy()
    train_dates = pd.to_datetime(features["flight_date"]) <= pd.Timestamp("2025-04-30")
    valid_dates = (pd.to_datetime(features["flight_date"]) >= pd.Timestamp("2025-05-01")) & (
        pd.to_datetime(features["flight_date"]) <= pd.Timestamp("2025-05-31")
    )
    row, model = _evaluate(
        _feature_frame(features),
        "logreg",
        _make_model,
        {"C": 1.0},
        train_dates.loc[features.index],
        valid_dates.loc[features.index],
    )
    assert row["n_train"] > 0 and row["n_valid"] > 0
    assert model.predict_proba(_feature_frame(features).drop(columns=["flight_id", "flight_date", "is_delayed"])) .shape[1] == 2


def test_round2_backtest_requires_eligible_candidate(features_small):
    validation, _ = candidate_validation(
        features_small,
        candidates=(("logreg_candidate", {"C": 1.0}),),
    )
    validation["status"] = "stopped_no_validation_gain"
    table = temporal_backtest(
        features_small,
        validation,
        candidates=(("logreg_candidate", {"C": 1.0}),),
    )
    assert set(table["status"]) == {"not_run_no_eligible_candidate"}
    assert len(table) == 2


def test_round2_backtest_accepts_at_most_one_eligible_candidate(features_small):
    validation = pd.DataFrame(
        {
            "candidate": ["lgbm_baseline", "candidate_a", "candidate_b"],
            "status": [
                "evaluated",
                "eligible_for_backtest",
                "stopped_no_validation_gain",
            ],
        }
    )
    table = temporal_backtest(
        features_small,
        validation,
        candidates=(
            ("candidate_a", {"num_leaves": 31}),
            ("candidate_b", {"num_leaves": 63}),
        ),
    )
    assert set(table["candidate"]) == {"lgbm_baseline", "candidate_a"}
    assert len(table) == 4


def test_calibrate_does_not_mutate_fitted_model(features_small):
    train = features_small[pd.to_datetime(features_small["flight_date"]) <= "2025-04-30"]
    valid = features_small[pd.to_datetime(features_small["flight_date"]) >= "2025-05-01"]
    columns = [c for c in features_small if c not in {"flight_id", "flight_date", "is_delayed"}]
    model = _make_model().fit(train[columns], train["is_delayed"])
    before = model.predict_proba(valid[columns])[:, 1].copy()
    calibrated = calibrate(model, valid[columns], valid["is_delayed"], method="sigmoid")
    assert calibrated.predict_proba(valid[columns]).shape == (len(valid), 2)
    assert np.allclose(model.predict_proba(valid[columns])[:, 1], before)
