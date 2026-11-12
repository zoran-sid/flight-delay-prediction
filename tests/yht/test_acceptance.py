"""YHT 待完成函数的验收测试：函数未实现时显示为“跳过”，实现后自动生效。"""

import pandas as pd

from flightdelay.data.clean import ANOMALY_RULES, anomaly_flags, clean_flights
from flightdelay.data.quality import daily_coverage, label_check


def _flights(raw_small, n):
    """n 个正常航班（未取消、未改航），日期各不相同，方便逐行改值。"""
    raw = raw_small[(raw_small["Cancelled"] == 0) & (raw_small["Diverted"] == 0)].head(n).copy()
    raw["FlightDate"] = [f"2025-06-{day:02d}" for day in range(1, n + 1)]
    return raw.reset_index(drop=True)


def test_daily_coverage_exact_values(raw_small):
    raw = _flights(raw_small, 4)
    raw["FlightDate"] = ["2025-06-02", "2025-06-01", "2025-06-02", "2025-06-02"]
    raw["Reporting_Airline"] = ["AA", "DL", "AA", "UA"]
    raw["Cancelled"] = [1.0, 0.0, 0.0, 0.0]
    table = daily_coverage(raw)
    assert list(table.columns) == ["flight_date", "flights", "carriers", "cancelled", "cancel_rate"]
    assert table["flight_date"].tolist() == ["2025-06-01", "2025-06-02"]
    assert table["flights"].tolist() == [1, 3]
    assert table["carriers"].tolist() == [1, 2]
    assert table["cancelled"].tolist() == [0, 1]
    assert table["cancel_rate"].tolist() == [0.0, 1 / 3]


def test_daily_coverage_accounts_for_every_flight(raw_small):
    table = daily_coverage(raw_small)
    assert table["flights"].sum() == len(raw_small)
    assert len(table) == raw_small["FlightDate"].nunique()
    assert table["flight_date"].is_monotonic_increasing


def test_label_check_exact_values(raw_small):
    raw = _flights(raw_small, 5)
    raw["ArrDelay"] = [20.0, 15.0, 3.0, 40.0, None]
    raw["ArrDel15"] = [1.0, 1.0, 0.0, 0.0, None]
    raw.loc[0, "Cancelled"] = 1.0  # 取消的航班不参与核对
    counts = label_check(raw).set_index("item")["count"].to_dict()
    assert counts == {"agree": 2, "disagree": 1, "unlabelled": 1}


def test_label_check_sample_is_consistent(raw_small):
    counts = label_check(raw_small).set_index("item")["count"]
    assert counts["disagree"] == 0 and counts["agree"] > 0


def test_anomaly_flags_exact_values(raw_small):
    raw = _flights(raw_small, 6)
    raw.loc[1, raw.columns] = raw.loc[0, raw.columns]  # 第 1 行与第 0 行完全相同
    raw.loc[2, "CRSDepTime"] = 2575  # 小时和分钟都不合法
    raw.loc[3, "Distance"] = 0.0
    raw.loc[4, "CRSElapsedTime"] = -5.0
    flags = anomaly_flags(raw)
    assert list(flags.columns) == ANOMALY_RULES
    assert flags.index.equals(raw.index)
    assert flags["duplicate"].tolist() == [False, True, False, False, False, False]
    assert flags["bad_time"].tolist() == [False, False, True, False, False, False]
    assert flags["bad_distance"].tolist() == [False, False, False, True, False, False]
    assert flags["bad_duration"].tolist() == [False, False, False, False, True, False]


def test_anomaly_flags_boundaries(raw_small):
    raw = _flights(raw_small, 4)
    raw["CRSDepTime"] = [0, 2400, 1060, 2359]
    raw.loc[3, "CRSArrTime"] = float("nan")
    raw.loc[0, "CRSElapsedTime"] = float("nan")  # 计划时长缺失不算异常
    flags = anomaly_flags(raw)
    assert flags["bad_time"].tolist() == [False, False, True, True]
    assert not flags["bad_duration"].any()


def test_flagged_rows_are_removed_from_clean_table(raw_small):
    raw = _flights(raw_small, 5)
    raw.loc[2, "Distance"] = -1.0
    assert anomaly_flags(raw)["bad_distance"].tolist() == [False, False, True, False, False]
    assert clean_flights(raw)["flight_id"].tolist() == [0, 1, 3, 4]


def test_sample_data_has_no_anomalies(raw_small):
    assert not anomaly_flags(raw_small).to_numpy().any()
