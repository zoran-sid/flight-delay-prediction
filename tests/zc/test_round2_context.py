"""Context membership, common-clock ordering and missing event regressions."""

import numpy as np
import pandas as pd
import pytest

from flightdelay.data.clean import clean_flights
from flightdelay.features.build import build_features
from flightdelay.features.context import observation_context
from flightdelay.schema import feature_columns, validate_features


def schedules(raw_small):
    raw = raw_small.head(4).copy().reset_index(drop=True)
    raw["FlightDate"] = "2025-05-03"
    raw["Reporting_Airline"] = ["AA", "AA", "UA", "UA"]
    raw["Tail_Number"] = ["N1", "N1", "N2", "N3"]
    raw["Origin"] = ["JFK", "ORD", "JFK", "JFK"]
    raw["Dest"] = ["ORD", "DEN", "ORD", "ORD"]
    raw["CRSDepTime"] = [1000, 950, 600, 1200]
    raw["CRSArrTime"] = [930, 1100, 630, 1230]
    raw["CRSElapsedTime"] = [30.0, 130.0, 90.0, 90.0]
    raw["DepDelay"] = 0.0
    raw["ArrDelay"] = 0.0
    raw["Cancelled"] = raw["Diverted"] = 0.0
    return raw


def test_predecessor_order_uses_common_clock_not_local_hhmm(raw_small):
    raw = schedules(raw_small)
    clean = clean_flights(raw)
    features = build_features(clean, lead_minutes=0, context=observation_context(raw)).set_index("flight_id")
    # JFK 10:00 = ORD 09:00. ORD 09:50 is the SECOND leg, despite a smaller HHMM.
    assert features.loc[0, "leg_of_day"] == 1
    assert features.loc[1, "leg_of_day"] == 2
    assert features.loc[1, "inbound_state"] == 3
    assert features.loc[1, "inbound_sched_gap"] == 20


def test_clock_graph_uses_global_support_instead_of_first_path(raw_small):
    template = schedules(raw_small).head(1)
    blocks = []
    # One bad ATL->BBB schedule conflicts with 10 ATL->CCC and 20 CCC->BBB schedules.
    for origin, dest, shift, n in [("ATL", "BBB", 0, 1), ("ATL", "CCC", 0, 10), ("CCC", "BBB", 60, 20)]:
        block = pd.concat([template] * n, ignore_index=True)
        block["Origin"], block["Dest"] = origin, dest
        block["CRSDepTime"], block["CRSArrTime"] = 800, 900 + shift // 60 * 100
        block["CRSElapsedTime"] = 60.0
        blocks.append(block)
    raw = pd.concat(blocks, ignore_index=True)
    raw["Flight_Number_Reporting_Airline"] = np.arange(len(raw))
    context = observation_context(raw)
    assert context.loc[0, "_dest_offset"] == 60
    assert not context.loc[0, "_clock_consistent"]
    assert context.loc[1:, "_clock_consistent"].all()


def test_duplicate_schedule_is_counted_once_without_using_its_outcomes(raw_small):
    raw = schedules(raw_small)
    duplicate = raw.iloc[[0]].copy()
    duplicate["ArrDelay"] = np.nan
    context = observation_context(pd.concat([raw, duplicate], ignore_index=True))
    assert context.flight_id.tolist() == [0, 1, 2, 3]


def test_cancelled_schedule_remains_in_context_and_missing_departure_is_not_observed(raw_small):
    raw = schedules(raw_small)
    raw.loc[2, "Cancelled"] = 1.0
    raw.loc[2, ["DepDelay", "ArrDelay"]] = np.nan
    context = observation_context(raw)
    assert len(context) == len(raw)
    result = build_features(clean_flights(raw), context=context).set_index("flight_id")
    # Target 3 predicts at JFK 10:00. The cancelled 06:00 flight has no observed departure.
    assert result.loc[3, "origin_recent_departures"] == 0
    assert result.loc[3, "origin_overdue_departures"] == 1


@pytest.mark.parametrize("flag", ["Cancelled", "Diverted"])
def test_future_outcome_changes_cohort_but_not_common_target_features(raw_small, flag):
    raw = schedules(raw_small)
    raw.loc[2, "ArrDelay"] = 400.0  # Arrival after the target's prediction time.
    changed = raw.copy()
    changed.loc[2, flag] = 1.0
    changed.loc[2, "ArrDelay"] = np.nan
    clean, other = clean_flights(raw), clean_flights(changed)
    assert 2 in set(clean.flight_id) and 2 not in set(other.flight_id)
    before = build_features(clean, context=observation_context(raw)).set_index("flight_id")
    after = build_features(other, context=observation_context(changed)).set_index("flight_id")
    columns = feature_columns(before.reset_index())
    pd.testing.assert_series_equal(before.loc[3, columns], after.loc[3, columns])


def test_future_departure_and_arrival_values_do_not_change_earlier_target(raw_small):
    raw = schedules(raw_small)
    changed = raw.copy()
    changed.loc[0, ["DepDelay", "ArrDelay"]] = [180.0, 240.0]
    # Target 1: T = ORD 07:50. JFK flight 0 has not yet departed in either world.
    first = build_features(clean_flights(raw), context=observation_context(raw)).set_index("flight_id")
    second = build_features(clean_flights(changed), context=observation_context(changed)).set_index("flight_id")
    cols = feature_columns(first.reset_index())
    pd.testing.assert_series_equal(first.loc[1, cols], second.loc[1, cols])


def test_context_ignores_target_label_columns_and_respects_shuffled_target_index(raw_small):
    raw = schedules(raw_small)
    clean = clean_flights(raw).iloc[::-1].copy()
    clean.index = [90, 70, 50, 30]
    reference = observation_context(raw)
    raw["ArrDel15"] = 99
    raw["Cancelled"] = raw["Diverted"] = 1
    pd.testing.assert_frame_equal(reference, observation_context(raw))
    result = validate_features(build_features(clean, context=reference))
    pd.testing.assert_frame_equal(result[["flight_id", "flight_date", "is_delayed"]], clean[["flight_id", "flight_date", "is_delayed"]])
    assert result.set_index("flight_id").loc[1, "leg_of_day"] == 2


def test_changes_to_june_schedules_cannot_change_may_features(raw_small):
    may = schedules(raw_small)
    june = may.copy()
    june["FlightDate"] = "2025-06-04"
    raw = pd.concat([may, june], ignore_index=True)
    changed = raw.copy()
    changed.loc[4:, ["Origin", "Dest", "Reporting_Airline"]] = ["XXX", "YYY", "ZZ"]
    first = build_features(clean_flights(raw), context=observation_context(raw)).iloc[:4]
    second = build_features(clean_flights(changed), context=observation_context(changed)).iloc[:4]
    pd.testing.assert_frame_equal(first, second)


def test_missing_clock_duration_and_empty_context_have_defined_fallbacks(raw_small):
    raw = schedules(raw_small).head(1)
    raw["CRSElapsedTime"] = np.nan
    result = validate_features(build_features(clean_flights(raw), context=observation_context(raw)))
    assert result["inbound_state"].item() == 0
    assert result["crs_elapsed_time"].item() == 0
    context = observation_context(raw)
    with pytest.raises(ValueError, match="unique"):
        build_features(clean_flights(raw), context=pd.concat([context, context]))
    with pytest.raises(ValueError, match="missing"):
        build_features(clean_flights(raw), context=context.iloc[:0])


def test_midnight_context_uses_previous_clock_day_without_crossing_missing_sample_dates(raw_small):
    raw = schedules(raw_small).head(2)
    raw["CRSDepTime"] = [2300, 2400]
    raw["CRSArrTime"] = [2330, 200]
    raw["CRSElapsedTime"] = [90.0, 180.0]
    result = build_features(clean_flights(raw), lead_minutes=0, context=observation_context(raw))
    assert result.loc[1, "leg_of_day"] == 2
    assert result.loc[1, "inbound_state"] == 3
    raw.loc[1, "FlightDate"] = "2025-05-07"
    result = build_features(clean_flights(raw), lead_minutes=0, context=observation_context(raw))
    assert result.loc[1, "inbound_state"] == 0
