import pandas as pd

from flightdelay.features.build import build_features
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
