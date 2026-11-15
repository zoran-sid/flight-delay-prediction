"""Predeclared ablations, future-month exclusion and availability coverage."""

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from flightdelay.evaluation.split import assign_split
from flightdelay.features.ablation import ABLATIONS, ablation_table
from flightdelay.features.audit import feature_availability
from flightdelay.features.build import build_features
from flightdelay.features.context import context_congestion, observation_context
from flightdelay.schema import feature_columns


def classifier():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def test_ablation_retains_all_predeclared_sets_and_only_validation(clean_small):
    features = build_features(clean_small)
    result = ablation_table(features, make_model=classifier)
    assert result.feature_set.tolist() == [name for name, _ in ABLATIONS]
    assert result.n_features.tolist() == [9, 11, 16, 20]
    assert set(result.split) == {"valid"}
    assert result.pr_auc.between(0, 1).all() and result.fit_seconds.ge(0).all()


def test_ablation_selection_path_ignores_invalid_test_features_and_labels(clean_small):
    features = build_features(clean_small)
    changed = features.copy()
    test = assign_split(features.flight_date).eq("test")
    changed.loc[test, "distance"] = np.inf
    changed.loc[test, "is_delayed"] = 1 - changed.loc[test, "is_delayed"]
    before = ablation_table(features, make_model=classifier).drop(columns="fit_seconds")
    after = ablation_table(changed, make_model=classifier).drop(columns="fit_seconds")
    pd.testing.assert_frame_equal(before, after)


def test_fixed_report_mode_has_same_validation_results_and_full_test_rows(clean_small):
    features = build_features(clean_small)
    valid = ablation_table(features, make_model=classifier).drop(columns="fit_seconds")
    report = ablation_table(features, make_model=classifier, include_test=True).drop(columns="fit_seconds")
    pd.testing.assert_frame_equal(valid, report.query("split == 'valid'").reset_index(drop=True))
    assert len(report) == 8


def test_availability_covers_all_features_with_explicit_assumptions(clean_small):
    table = feature_availability()
    assert set(table.feature) == set(feature_columns(build_features(clean_small)))
    assert table[["source", "available_event", "clock", "assumption", "test"]].notna().all().all()
    assert table.loc[table.group == "inbound", "assumption"].str.contains("tail assignment assumed").all()


def test_context_congestion_uses_arrival_calendar_day_not_service_date(raw_small):
    raw = raw_small.head(2).copy()
    raw["FlightDate"] = "2025-05-03"
    raw["Origin"] = "AAA"
    raw["Dest"] = "BBB"
    raw["CRSDepTime"] = [2300, 100]
    raw["CRSArrTime"] = [100, 300]
    raw["CRSElapsedTime"] = [120.0, 120.0]
    context = observation_context(raw)
    context.loc[1, "crs_arr_ts"] = pd.Timestamp("2025-05-03 01:30")
    counts = context_congestion(context)
    # Both say HH=01 but one arrives May 4 and one May 3.
    assert counts.dest_hour_flights.tolist() == [1, 1]
