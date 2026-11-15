"""第二轮：边界条件、官方参考标签、时钟与样本人群审计的单元测试。维护：YHT。"""

import numpy as np
import pandas as pd
import pytest

from flightdelay.data.audit import clock_audit, cohort_audit
from flightdelay.data.clean import _minutes, add_timestamps, anomaly_flags, clean_flights
from flightdelay.data.quality import label_check, label_reference_audit


def _flights(raw_small, n):
    """n 个正常航班（未取消、未改航），日期各不相同，方便逐行改值。"""
    raw = raw_small[(raw_small["Cancelled"] == 0) & (raw_small["Diverted"] == 0)].head(n).copy()
    raw["FlightDate"] = [f"2025-06-{day:02d}" for day in range(1, n + 1)]
    return raw.reset_index(drop=True)


# ---------------------------------------------------------------- hhmm 边界


def test_valid_hhmm_rejects_fractional_and_infinite(raw_small):
    raw = _flights(raw_small, 5)
    raw["CRSDepTime"] = [2400.0, 830.5, np.inf, 1060.0, 2359.0]
    raw["CRSArrTime"] = [0.0, 830.0, 1200.0, 1200.0, 2359.0]
    flags = anomaly_flags(raw)
    # 2400 合法；830.5 不是整分钟；inf 不是有限数；1060 的分钟部分是 60；2359 合法
    assert flags["bad_time"].tolist() == [False, True, True, True, False]


def test_bad_distance_and_duration_flag_non_finite_but_not_missing(raw_small):
    raw = _flights(raw_small, 5)
    raw["Distance"] = [np.inf, 0.0, np.nan, 100.0, 500.0]
    raw["CRSElapsedTime"] = [np.inf, -5.0, np.nan, 0.0, 120.0]
    flags = anomaly_flags(raw)
    assert flags["bad_distance"].tolist() == [True, True, True, False, False]
    # 计划时长缺失不算异常，有限的正数才算正常
    assert flags["bad_duration"].tolist() == [True, True, False, True, False]


def test_minutes_maps_2400_to_next_midnight(raw_small):
    assert _minutes(pd.Series([0, 2359, 2400])).tolist() == [0, 1439, 1440]

    raw = _flights(raw_small, 1)
    raw["CRSDepTime"] = 2400
    raw["CRSArrTime"] = 200
    raw["CRSElapsedTime"] = 120.0
    clean = add_timestamps(clean_flights(raw))
    row = clean.iloc[0]
    # 24:00 起飞 = 次日 0 点，02:00 到达仍在同一天，时差 0；把 2400 当成当天 0 点会让时间戳错一天
    assert row["crs_dep_ts"] == row["flight_date"] + pd.Timedelta(days=1)
    assert row["crs_arr_ts"] == row["flight_date"] + pd.Timedelta(days=1, hours=2)
    assert row["clock_shift_min"] == 0


# ------------------------------------------------------- 官方参考标签


def test_label_check_invalid_reference_is_unlabelled(raw_small):
    raw = _flights(raw_small, 3)
    raw["ArrDelay"] = [20.0, 20.0, 3.0]
    raw["ArrDel15"] = [np.nan, 2.0, 0.0]
    counts = label_check(raw).set_index("item")["count"].to_dict()
    # ArrDel15 是 2 不是 0/1，不能拿来比较；缺失的也一样，都不能当成“一致”
    assert counts == {"agree": 1, "disagree": 0, "unlabelled": 2}


def test_label_check_three_rows_cover_every_kept_flight(raw_small):
    counts = label_check(raw_small).set_index("item")["count"]
    kept = ((raw_small["Cancelled"].fillna(0) != 1) & (raw_small["Diverted"].fillna(0) != 1)).sum()
    assert counts[["agree", "disagree", "unlabelled"]].sum() == kept


def test_label_reference_audit_counts_where_the_reference_is_missing(raw_small):
    raw = _flights(raw_small, 5)
    raw["ArrDelay"] = [20.0, None, 10.0, 40.0, None]
    raw["ArrDel15"] = [1.0, 1.0, 0.0, np.nan, 2.0]
    raw.loc[4, "Cancelled"] = 1.0
    table = label_reference_audit(raw).set_index("check")
    rows = table["rows"]
    assert rows["flights"] == 5
    assert rows["cancelled"] == 1
    assert rows["reference_missing"] == 1
    assert rows["reference_outside_0_1"] == 1
    assert rows["reference_missing_on_completed_flight"] == 1
    assert rows["cancelled_or_diverted_with_reference"] == 1
    assert rows["arr_delay_missing"] == 2
    assert rows["reference_present_but_arr_delay_missing"] == 2
    assert rows["arr_delay_present_but_reference_missing"] == 1
    assert rows["comparable"] == 2
    assert rows["agree"] == 2 and rows["disagree"] == 0
    assert table.loc["agree", "share_of_flights"] == pytest.approx(2 / 5)


# ------------------------------------------------------------- 时钟审计


def test_clock_audit_reconciles_with_raw_and_clean(raw_small):
    clean = clean_flights(raw_small)
    table = clock_audit(raw_small, clean)
    assert list(table.columns) == ["table", "check", "rows", "share_of_table", "example_flight_id"]

    raw_rows = table[table["table"] == "raw"].set_index("check")["rows"]
    assert raw_rows["flights"] == len(raw_small)
    assert raw_rows["missing_scheduled_duration"] == int(raw_small["CRSElapsedTime"].isna().sum())
    assert raw_rows["hhmm_present_but_not_integer"] == 0
    assert raw_rows["hhmm_missing"] == 0

    clean_rows = table[table["table"] == "clean"].set_index("check")["rows"]
    assert clean_rows["flights"] == len(clean)
    assert clean_rows["non_integer_clock_shift"] == int((clean["clock_shift_min"] % 60 != 0).sum())
    assert clean_rows["clock_shift_abs_at_least_12h"] == 0
    # 合成数据先把计划排在统一时钟上、再换成各机场时钟，所以换回同一时钟后不应出现负的飞行时间
    assert clean_rows["actual_arrival_before_departure_after_clock_shift"] == 0


def test_clock_audit_gives_an_example_flight_for_nonzero_rows(raw_small):
    clean = clean_flights(raw_small)
    table = clock_audit(raw_small, clean).set_index("check")
    for check, row in table.iterrows():
        if row["rows"] > 0 and check != "flights":
            assert pd.notna(row["example_flight_id"]), check
            assert 0 <= int(row["example_flight_id"]) < len(clean), check
        assert 0 <= row["share_of_table"] <= 1, check


def test_clock_audit_predecessor_rows_partition_the_clean_table(raw_small):
    clean = clean_flights(raw_small)
    rows = clock_audit(raw_small, clean).query("table == 'clean'").set_index("check")["rows"]
    assert rows["same_day_predecessor"] + rows["no_same_day_predecessor"] == rows["flights"]
    assert rows["unconnected_same_day_predecessor"] <= rows["same_day_predecessor"]
    assert rows["predecessor_with_negative_scheduled_ground_time"] <= rows["same_day_predecessor"]
    assert rows["predecessor_order_flip_after_clock_shift"] <= rows["predecessor_with_negative_scheduled_ground_time"]


def test_clock_audit_flags_impossible_same_aircraft_turn(raw_small):
    raw = _flights(raw_small, 2)
    raw["FlightDate"] = "2025-06-01"
    raw["Tail_Number"] = "N100YH"
    raw["Reporting_Airline"] = "AA"
    raw["Flight_Number_Reporting_Airline"] = [100.0, 101.0]
    raw["Origin"] = ["AAA", "BBB"]
    raw["Dest"] = ["BBB", "CCC"]
    # 前一段 08:00–10:00，后一段 09:00 起飞：同一架飞机接不上
    raw["CRSDepTime"] = [800, 900]
    raw["CRSArrTime"] = [1000, 1100]
    raw["CRSElapsedTime"] = [120.0, 120.0]
    rows = clock_audit(raw, clean_flights(raw)).query("table == 'clean'").set_index("check")["rows"]
    assert rows["same_day_predecessor"] == 1
    assert rows["no_same_day_predecessor"] == 1
    assert rows["early_departure_without_predecessor"] == 0
    assert rows["unconnected_same_day_predecessor"] == 0
    assert rows["predecessor_with_negative_scheduled_ground_time"] == 1
    assert rows["predecessor_order_flip_after_clock_shift"] == 0


# ------------------------------------------------------------- 人群审计


def test_cohort_audit_matches_the_clean_table(raw_small):
    clean = clean_flights(raw_small)
    table = cohort_audit(raw_small, clean)
    assert list(table.columns) == [
        "group",
        "period",
        "flights",
        "cancelled",
        "diverted",
        "modellable",
        "excluded",
        "exclude_rate",
    ]
    total = table[table["group"] == "total"].iloc[0]
    assert total["flights"] == len(raw_small)
    assert total["modellable"] == len(clean)
    assert total["excluded"] == len(raw_small) - len(clean)
    assert total["exclude_rate"] == pytest.approx(total["excluded"] / total["flights"])

    months = table[table["group"] == "month"]
    assert months["flights"].sum() == len(raw_small)
    assert months["modellable"].sum() == len(clean)
    assert months["period"].is_monotonic_increasing

    splits = table[table["group"] == "split"].set_index("period")
    assert splits["flights"].sum() == len(raw_small)
    assert splits["modellable"].sum() == len(clean)


def test_cohort_audit_uses_the_contract_split_boundaries(raw_small):
    raw = _flights(raw_small, 3)
    raw["FlightDate"] = ["2025-04-30", "2025-05-31", "2025-06-01"]
    clean = clean_flights(raw)
    splits = cohort_audit(raw, clean).query("group == 'split'").set_index("period")
    assert splits.loc["train", "flights"] == 1
    assert splits.loc["valid", "flights"] == 1
    assert splits.loc["test", "flights"] == 1
