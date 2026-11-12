"""TYX 待完成函数的验收测试：函数未实现时显示为“跳过”，实现后自动生效。

下面的时刻都按 LEAD_MINUTES = 120、STATUS_WINDOW_MINUTES = 180 写。
"""

import pandas as pd
import pytest

from flightdelay.config import LEAD_MINUTES, STATUS_WINDOW_MINUTES
from flightdelay.features.build import build_features
from flightdelay.features.catalog import CATALOG, feature_catalog
from flightdelay.features.congestion import congestion_features
from flightdelay.features.inbound import INBOUND_COLUMNS, inbound_features
from flightdelay.features.status import STATUS_COLUMNS, airport_status_features
from flightdelay.schema import TARGET, feature_columns, validate_features

DAY = "2025-06-02"


def _flights(clean_small, **columns):
    """取若干行清洗表并覆盖指定列；索引故意不从 0 开始，检查返回的索引是否对齐。"""
    n = len(next(iter(columns.values())))
    clean = clean_small.head(n).copy()
    clean.index = range(100, 100 + n)
    for name, values in columns.items():
        clean[name] = values
    if "flight_date" in columns:
        clean["flight_date"] = pd.to_datetime(clean["flight_date"])
    return clean


def _timed(clean_small, rows, columns):
    """rows 的每一行按 columns 给值；时刻写成 "HH:MM"（当天）或完整时间戳，自动补上 act_dep_ts、act_arr_ts。"""
    values = {name: [row[i] for row in rows] for i, name in enumerate(columns)}
    for name in ("crs_dep_ts", "crs_arr_ts"):
        if name in values:
            values[name] = pd.to_datetime([t if len(t) > 5 else f"{DAY} {t}" for t in values[name]])
    values.setdefault("flight_date", [str(t.date()) for t in values["crs_dep_ts"]])
    clean = _flights(clean_small, **values)
    clean["act_dep_ts"] = clean["crs_dep_ts"] + pd.to_timedelta(clean["dep_delay"], unit="m")
    if "crs_arr_ts" in values:
        clean["act_arr_ts"] = clean["crs_arr_ts"] + pd.to_timedelta(clean["arr_delay"], unit="m")
    return clean


def test_constants_match_the_times_written_in_these_tests():
    assert (LEAD_MINUTES, STATUS_WINDOW_MINUTES) == (120, 180)


def test_feature_catalog_describes_every_feature(clean_small):
    features = build_features(clean_small)
    table = feature_catalog(features)
    assert table["feature"].tolist() == feature_columns(features)
    assert table["description"].str.len().gt(0).all()


def test_feature_catalog_rejects_undocumented_feature(features_small):
    with pytest.raises(KeyError, match="mystery"):
        feature_catalog(features_small[["flight_id", "flight_date", TARGET]].assign(mystery=1.0))


# ---------------------------------------------------------------- 拥堵


def test_congestion_exact_values(clean_small):
    clean = _flights(
        clean_small,
        flight_date=["2025-06-01"] * 4 + ["2025-06-02"],
        origin=["ATL", "ATL", "ATL", "DEN", "ATL"],
        dest=["JFK", "JFK", "LAX", "JFK", "JFK"],
        crs_dep_time=[900, 959, 1000, 905, 930],
        crs_arr_time=[1130, 1200, 1130, 1159, 1130],
    )
    block = congestion_features(clean)
    assert block.index.equals(clean.index)
    assert list(block.columns) == ["origin_hour_flights", "dest_hour_flights"]
    assert block["origin_hour_flights"].tolist() == [2, 2, 1, 1, 1]
    assert block["dest_hour_flights"].tolist() == [2, 1, 1, 2, 1]


def test_congestion_treats_2400_as_midnight(clean_small):
    clean = _flights(
        clean_small,
        flight_date=["2025-06-01"] * 2,
        origin=["ATL", "ATL"],
        dest=["JFK", "JFK"],
        crs_dep_time=[2400, 15],
        crs_arr_time=[300, 345],
    )
    assert congestion_features(clean)["origin_hour_flights"].tolist() == [2, 2]


# ---------------------------------------------------------------- 来程飞机

INBOUND_INPUT = ["tail_number", "origin", "dest", "crs_dep_ts", "crs_arr_ts", "clock_shift_min", "dep_delay", "arr_delay"]


def test_inbound_exact_values_for_each_state(clean_small):
    # 飞机 N1 一天飞四段，时区一路向西（每段到达地时钟慢 60 分钟）。行的顺序故意打乱。
    rows = [
        # D：LAX 15:00 起飞，T = 13:00。上一段 C 实际 15:20 到，未到达；C 实际起飞 13:55（DEN 时钟）
        #    = 12:55（LAX 时钟）< T，所以在途，延误取 C 的起飞延误 100；计划过站 15:00 − 13:45 = 75
        ("N1", "LAX", "SFO", "15:00", "16:20", 0.0, 0.0, 0.0),
        # B：ORD 10:00 起飞，T = 08:00。上一段 A 实际 07:35 到 < T，已到达，延误取 A 的到达延误 5；过站 150
        ("N1", "ORD", "DEN", "10:00", "11:30", -60.0, 90.0, 80.0),
        # A：当天第一段，没有上一段
        ("N1", "JFK", "ORD", "06:00", "07:30", -60.0, 10.0, 5.0),
        # C：DEN 12:15 起飞，T = 10:15。上一段 B 实际起飞 11:30（ORD 时钟）= 10:30（DEN 时钟）>= T，未起飞；
        #    B 计划起飞 10:00（ORD）= 09:00（DEN），到 T 已经晚了 75 分钟；计划过站 12:15 − 11:30 = 45
        ("N1", "DEN", "LAX", "12:15", "13:45", -60.0, 100.0, 95.0),
        # 另一架飞机，只有一段
        ("N2", "SEA", "PHX", "09:00", "12:00", 60.0, 0.0, 0.0),
    ]
    clean = _timed(clean_small, rows, INBOUND_INPUT)
    block = inbound_features(clean)
    assert block.index.equals(clean.index)
    assert list(block.columns) == INBOUND_COLUMNS
    assert block["leg_of_day"].tolist() == [4, 2, 1, 3, 1]
    assert block["tail_flights_that_day"].tolist() == [4, 4, 4, 4, 1]
    assert block["inbound_state"].tolist() == [2, 3, 0, 1, 0]
    assert block["inbound_delay"].tolist() == pytest.approx([100, 5, 0, 75, 0])
    assert block["inbound_sched_gap"].tolist() == pytest.approx([75, 150, 0, 45, 0])


def test_inbound_boundaries_are_strict(clean_small):
    rows = [
        ("N1", "JFK", "ORD", "06:00", "08:00", 0.0, 0.0, 0.0),  # 08:00 到达
        ("N1", "ORD", "DEN", "10:00", "12:00", 0.0, 0.0, 0.0),  # T = 08:00：上一段恰好在 T 到达，不算已到达
        ("N2", "JFK", "ORD", "08:00", "10:00", 0.0, 0.0, 0.0),  # 08:00 起飞
        ("N2", "ORD", "DEN", "10:00", "12:00", 0.0, 0.0, 0.0),  # T = 08:00：上一段恰好在 T 起飞，不算已起飞
        ("N3", "JFK", "ORD", "09:00", "11:00", 0.0, 0.0, 0.0),  # 还没到计划起飞时间
        ("N3", "ORD", "DEN", "12:00", "14:00", 0.0, 0.0, 0.0),  # T = 10:00：上一段 09:00 起飞，在途，延误 0
    ]
    block = inbound_features(_timed(clean_small, rows, INBOUND_INPUT))
    assert block["inbound_state"].tolist() == [0, 2, 0, 1, 0, 2]
    assert block["inbound_delay"].tolist() == pytest.approx([0, 0, 0, 0, 0, 0])


def test_inbound_needs_same_aircraft_same_day_and_connecting_airport(clean_small):
    rows = [
        ("N1", "BOS", "ATL", "06:00", "08:30", 0.0, 30.0, 40.0),
        ("N1", "MCO", "JFK", "12:00", "14:30", 0.0, 0.0, 0.0),  # 上一个航班到的是 ATL，不是 MCO
        (None, "ATL", "DFW", "12:00", "13:30", -60.0, 0.0, 0.0),  # 没有尾号
        ("N2", "BOS", "ATL", "2025-06-06 06:00", "2025-06-06 08:30", 0.0, 30.0, 40.0),
        ("N2", "ATL", "DFW", "2025-06-10 12:00", "2025-06-10 13:30", -60.0, 0.0, 0.0),  # 上一个航班在另一天
    ]
    block = inbound_features(_timed(clean_small, rows, INBOUND_INPUT))
    assert block["leg_of_day"].tolist() == [1, 2, 1, 1, 1]
    assert block["tail_flights_that_day"].tolist() == [2, 2, 1, 1, 1]
    assert block["inbound_state"].tolist() == [0, 0, 0, 0, 0]
    assert block["inbound_delay"].tolist() == pytest.approx([0] * 5)
    assert block["inbound_sched_gap"].tolist() == pytest.approx([0] * 5)


def test_inbound_does_not_use_what_happens_after_prediction_time(clean_small):
    rows = [
        ("N1", "JFK", "ORD", "08:30", "10:00", -60.0, 5.0, 0.0),  # 08:35 起飞，10:00（ORD）到
        ("N1", "ORD", "DEN", "11:00", "12:30", -60.0, 0.0, 0.0),  # T = 09:00，上一段在途
    ]
    early = _timed(clean_small, rows, INBOUND_INPUT)
    rows[0] = ("N1", "JFK", "ORD", "08:30", "10:00", -60.0, 5.0, 180.0)  # 同一航班，但最后晚到了 3 小时
    late = _timed(clean_small, rows, INBOUND_INPUT)
    pd.testing.assert_frame_equal(inbound_features(early), inbound_features(late))


def test_inbound_on_sample_data(clean_small):
    block = inbound_features(clean_small)
    assert block.index.equals(clean_small.index)
    assert block.notna().all().all()
    assert set(block["inbound_state"]) == {0, 1, 2, 3}
    assert (block.loc[block["inbound_state"] == 0, ["inbound_delay", "inbound_sched_gap"]] == 0).all().all()
    assert block["leg_of_day"].between(1, block["tail_flights_that_day"]).all()


# ---------------------------------------------------------------- 机场近况

STATUS_INPUT = ["origin", "crs_dep_ts", "dep_delay"]


def test_airport_status_exact_values(clean_small):
    rows = [
        ("ATL", "06:00", 0.0),  # 06:00 起飞
        ("ATL", "07:00", 30.0),  # 07:30 起飞
        ("ATL", "08:00", 240.0),  # 12:00 才起飞
        # T = 08:00，窗口 [05:00, 08:00)：06:00 和 07:30 两班，平均延误 15，一半延误；积压 2 − 2 = 0
        ("ATL", "10:00", -5.0),  # 09:55 起飞
        # T = 09:30，窗口 [06:30, 09:30)：只有 07:30 那班；计划 09:15 前该飞的有 3 班，实际飞走 2 班，积压 1
        ("ATL", "11:30", 0.0),
        ("DEN", "11:30", 0.0),  # 另一个机场
        ("ATL", "2025-06-06 11:30", 0.0),  # 另一天
    ]
    clean = _timed(clean_small, rows, STATUS_INPUT)
    block = airport_status_features(clean)
    assert block.index.equals(clean.index)
    assert list(block.columns) == STATUS_COLUMNS
    assert block["origin_recent_departures"].tolist() == [0, 0, 0, 2, 1, 0, 0]
    assert block["origin_recent_dep_delay"].tolist() == pytest.approx([0, 0, 0, 15, 30, 0, 0])
    assert block["origin_recent_late_share"].tolist() == pytest.approx([0, 0, 0, 0.5, 1, 0, 0])
    assert block["origin_overdue_departures"].tolist() == [0, 0, 0, 0, 1, 0, 0]


def test_airport_status_window_boundaries(clean_small):
    rows = [
        ("ATL", "07:00", 0.0),  # 07:00 起飞：对最后一班来说恰好在窗口起点，算在内
        ("ATL", "09:00", 60.0),  # 10:00 起飞：恰好等于最后一班的 T，不算
        ("ATL", "06:59", -10.0),  # 06:49 起飞：早于窗口
        ("ATL", "12:00", 0.0),  # T = 10:00，窗口 [07:00, 10:00)
    ]
    block = airport_status_features(_timed(clean_small, rows, STATUS_INPUT))
    assert block["origin_recent_departures"].tolist()[-1] == 1
    assert block["origin_recent_dep_delay"].tolist()[-1] == pytest.approx(0)
    # 计划 09:45 前该飞的有 3 班，10:00 前实际飞走 2 班
    assert block["origin_overdue_departures"].tolist()[-1] == 1


def test_airport_status_early_departures_count_as_zero_delay(clean_small):
    rows = [("ATL", "06:00", -20.0), ("ATL", "06:30", 10.0), ("ATL", "09:00", 0.0)]
    block = airport_status_features(_timed(clean_small, rows, STATUS_INPUT))
    assert block["origin_recent_departures"].tolist() == [0, 0, 2]
    assert block["origin_recent_dep_delay"].tolist()[-1] == pytest.approx(5)
    assert block["origin_recent_late_share"].tolist()[-1] == pytest.approx(0)


def test_airport_status_on_sample_data(clean_small):
    block = airport_status_features(clean_small)
    assert block.index.equals(clean_small.index)
    assert block.notna().all().all()
    assert (block >= 0).all().all()
    assert block["origin_recent_late_share"].le(1).all()
    assert block["origin_recent_departures"].gt(0).any()


def test_all_groups_together_meet_the_contract(clean_small):
    for group in (congestion_features, inbound_features, airport_status_features):
        group(clean_small.head(50))  # 任何一组未实现时，本测试显示为跳过
    features = validate_features(build_features(clean_small))
    assert set(feature_columns(features)) == set(CATALOG)
