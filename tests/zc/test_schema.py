import numpy as np
import pytest

from flightdelay.config import Workspace
from flightdelay.schema import (
    ContractError,
    feature_columns,
    validate_clean,
    validate_features,
    validate_predictions,
)


def test_sample_tables_meet_their_contracts(clean_small, features_small, predictions_small):
    validate_clean(clean_small)
    validate_features(features_small)
    validate_predictions(predictions_small)


def test_clean_rejects_missing_column(clean_small):
    with pytest.raises(ContractError, match="distance"):
        validate_clean(clean_small.drop(columns=["distance"]))


def test_clean_rejects_duplicate_flight_id(clean_small):
    clean_small.loc[1, "flight_id"] = clean_small.loc[0, "flight_id"]
    with pytest.raises(ContractError, match="flight_id"):
        validate_clean(clean_small)


def test_clean_rejects_wrong_type_and_missing_value(clean_small):
    with pytest.raises(ContractError, match="crs_dep_time"):
        validate_clean(clean_small.astype({"crs_dep_time": "float64"}))
    clean_small.loc[0, "carrier"] = None
    with pytest.raises(ContractError, match="carrier"):
        validate_clean(clean_small)


def test_clean_allows_missing_tail_number_and_delay_causes(clean_small):
    clean_small.loc[0, ["tail_number", "weather_delay"]] = [None, np.nan]
    validate_clean(clean_small)


@pytest.mark.parametrize("leak", ["arr_delay", "DepDelay", "taxi_out", "ArrDel15", "Cancelled"])
def test_features_reject_outcome_columns(features_small, leak):
    with pytest.raises(ContractError, match=leak):
        validate_features(features_small.assign(**{leak: 1.0}))


def test_features_reject_missing_text_and_empty(features_small):
    with pytest.raises(ContractError, match="distance"):
        validate_features(features_small.assign(distance=np.nan))
    with pytest.raises(ContractError, match="carrier"):
        validate_features(features_small.assign(carrier="AA"))
    with pytest.raises(ContractError, match="没有特征列"):
        validate_features(features_small.drop(columns=feature_columns(features_small)))


def test_predictions_reject_bad_probability_split_and_duplicates(predictions_small):
    with pytest.raises(ContractError, match="y_prob"):
        validate_predictions(predictions_small.assign(y_prob=1.2))
    with pytest.raises(ContractError, match="split"):
        validate_predictions(predictions_small.assign(split="holdout"))
    doubled = predictions_small.loc[[0, 0]]
    with pytest.raises(ContractError, match="唯一"):
        validate_predictions(doubled)


def test_workspace_keeps_sample_output_away_from_real_reports(tmp_path):
    real, sample = Workspace("real", tmp_path), Workspace("sample", tmp_path)
    assert real.report_dir("zc") == tmp_path / "reports" / "zc"
    assert sample.report_dir("zc") == tmp_path / "artifacts" / "sample" / "reports" / "zc"
    with pytest.raises(ValueError):
        real.report_dir("nobody")
