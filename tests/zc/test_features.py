import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from flightdelay.features.build import build_features
from flightdelay.features.lead_curve import AFTER_TAKEOFF, CURVE_COLUMNS, lead_time_curve, plot_lead_time_curve
from flightdelay.schema import KEYS, OUTCOME_COLUMNS, TARGET, feature_columns, validate_features


def test_feature_table_meets_contract(clean_small):
    validate_features(build_features(clean_small))


def test_one_row_per_flight_with_same_keys_and_label(clean_small):
    features = build_features(clean_small)
    pd.testing.assert_frame_equal(features[[*KEYS, TARGET]], clean_small[[*KEYS, TARGET]])


def test_no_outcome_column_is_used_as_feature(clean_small):
    assert not set(feature_columns(build_features(clean_small))) & set(OUTCOME_COLUMNS)


def test_departure_time_features(clean_small):
    clean = clean_small.head(2).copy()
    clean["crs_dep_time"] = [5, 2359]
    features = build_features(clean)
    assert features["dep_hour"].tolist() == [0, 23]
    assert features["dep_minute_of_day"].tolist() == [5, 23 * 60 + 59]


def test_missing_scheduled_duration_is_filled(clean_small):
    clean = clean_small.copy()
    clean.loc[clean.index[:10], "crs_elapsed_time"] = float("nan")
    validate_features(build_features(clean))


def test_build_is_deterministic(clean_small):
    pd.testing.assert_frame_equal(build_features(clean_small), build_features(clean_small))


def test_default_lead_is_the_agreed_prediction_time(clean_small):
    pd.testing.assert_frame_equal(build_features(clean_small), build_features(clean_small, lead_minutes=120))


def test_a_shorter_lead_knows_more_about_the_inbound_aircraft(clean_small):
    early = build_features(clean_small, lead_minutes=360)
    late = build_features(clean_small, lead_minutes=0)
    assert (late["inbound_state"] >= early["inbound_state"]).all()
    assert (late["inbound_state"] == 3).sum() > (early["inbound_state"] == 3).sum()
    assert late["dep_hour"].equals(early["dep_hour"])  # 只用计划信息的特征不受影响


def test_lead_time_curve(tmp_path, clean_small):
    curve = lead_time_curve(clean_small, leads=(240, 0), make_model=lambda: make_pipeline(StandardScaler(), LogisticRegression()))
    assert list(curve.columns) == CURVE_COLUMNS
    assert curve["prediction_time"].tolist() == ["240 min before departure", "0 min before departure", AFTER_TAKEOFF]
    assert curve["lead_minutes"].tolist()[:2] == [240, 0] and pd.isna(curve["lead_minutes"].iloc[2])
    scores = curve["test_pr_auc"].tolist()
    assert scores[0] < scores[1] < scores[2]  # 越晚预测知道得越多
    plot_lead_time_curve(curve, tmp_path / "curve.png")
    assert (tmp_path / "curve.png").stat().st_size > 0
