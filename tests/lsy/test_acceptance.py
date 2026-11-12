"""LSY 待完成函数的验收测试：函数未实现时显示为“跳过”，实现后自动生效。"""

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

from flightdelay.evaluation.split import assign_split
from flightdelay.models.baselines import GroupRateBaseline
from flightdelay.models.calibrate import calibrate
from flightdelay.models.registry import build_models
from flightdelay.models.train import fit_predict
from flightdelay.models.tune import tune
from flightdelay.schema import TARGET, feature_columns


def test_group_rate_baseline_exact_values():
    X = pd.DataFrame({"dep_hour": [8, 8, 8, 20], "distance": [1.0, 2.0, 3.0, 4.0]})
    model = GroupRateBaseline(columns=("dep_hour",), prior_weight=2.0)
    assert model.fit(X, pd.Series([0, 0, 1, 1])) is model
    # 平均延误率 0.5；8 点：(1 + 2·0.5)/(3 + 2) = 0.4；20 点：(1 + 1)/(1 + 2)；没见过的 3 点用 0.5
    proba = model.predict_proba(pd.DataFrame({"dep_hour": [8, 20, 3], "distance": [0.0, 0.0, 0.0]}))
    assert proba.shape == (3, 2)
    assert proba[:, 1] == pytest.approx([0.4, 2 / 3, 0.5])
    assert proba.sum(axis=1) == pytest.approx([1.0, 1.0, 1.0])
    assert model.predict(X).tolist() == [0, 0, 0, 1]


def test_group_rate_baseline_with_two_columns_and_clone():
    X = pd.DataFrame({"dep_hour": [8, 8, 9, 9], "day_of_week": [1, 2, 1, 1]})
    model = clone(GroupRateBaseline(columns=("dep_hour", "day_of_week"), prior_weight=0.0)).fit(X, [1, 0, 1, 0])
    assert model.predict_proba(X)[:, 1] == pytest.approx([1.0, 0.0, 0.5, 0.5])


def test_group_rate_baseline_runs_in_the_pipeline(features_small):
    GroupRateBaseline().fit(features_small[["dep_hour"]], features_small[TARGET])  # 未实现时本测试显示为跳过
    predictions, fitted = fit_predict(features_small, {"hour_rate": build_models()["hour_rate"]}, calibrated=())
    assert "hour_rate" in fitted
    assert predictions["y_prob"].between(0, 1).all() and predictions["y_prob"].nunique() > 1


def _make_logreg(C=1.0):
    return LogisticRegression(C=C, max_iter=500)


def test_tune_returns_one_sorted_row_per_combination(features_small):
    table = tune(features_small, _make_logreg, {"C": [0.01, 1.0, 100.0]})
    assert sorted(table["C"]) == [0.01, 1.0, 100.0]
    assert {"valid_pr_auc", "fit_seconds"} <= set(table.columns)
    assert table["valid_pr_auc"].is_monotonic_decreasing
    assert table["valid_pr_auc"].between(0, 1).all() and table["fit_seconds"].ge(0).all()


def test_tune_covers_every_combination_of_two_parameters(features_small):
    make = lambda C, fit_intercept: LogisticRegression(C=C, fit_intercept=fit_intercept, max_iter=500)
    table = tune(features_small, make, {"C": [0.1, 1.0], "fit_intercept": [True, False]})
    assert len(table) == 4
    assert len(table[["C", "fit_intercept"]].drop_duplicates()) == 4


def test_tune_never_uses_the_test_period(features_small):
    changed = features_small.copy()
    test = assign_split(changed["flight_date"]) == "test"
    changed.loc[test, TARGET] = 1 - changed.loc[test, TARGET]
    changed.loc[test, "distance"] = 0.0
    grid = {"C": [0.01, 1.0]}
    scores = lambda frame: tune(frame, _make_logreg, grid).sort_values("C")["valid_pr_auc"].tolist()
    assert scores(features_small) == pytest.approx(scores(changed))


def test_calibrate_does_not_hurt_brier_on_validation_data(features_small):
    split = assign_split(features_small["flight_date"])
    columns = feature_columns(features_small)
    train, valid = features_small[split == "train"], features_small[split == "valid"]
    model = LogisticRegression(max_iter=500, class_weight="balanced").fit(train[columns], train[TARGET])
    before = model.predict_proba(valid[columns])[:, 1]

    calibrated = calibrate(model, valid[columns], valid[TARGET])
    after = calibrated.predict_proba(valid[columns])
    assert after.shape == (len(valid), 2)
    assert ((after >= 0) & (after <= 1)).all()
    assert brier_score_loss(valid[TARGET], after[:, 1]) <= brier_score_loss(valid[TARGET], before) + 1e-9
    assert np.allclose(model.predict_proba(valid[columns])[:, 1], before)  # 原模型不变


def test_calibrated_model_appears_in_predictions(features_small):
    predictions, fitted = fit_predict(features_small, {"logreg": _make_logreg()}, calibrated=("logreg",))
    calibrate(fitted["logreg"], features_small[feature_columns(features_small)], features_small[TARGET])
    assert set(predictions["model"]) == {"logreg", "logreg_cal"}
