"""GSB 第二轮新增测试：每日延误率图的分期汇总与特征分组重要性。"""

import pandas as pd
import pytest

from flightdelay.config import TRAIN_END, VALID_END
from flightdelay.eda.explain import feature_group, group_importance
from flightdelay.eda.patterns import daily_delay_rate, plot_daily_delay_rate, split_summary
from flightdelay.schema import TARGET


def _clean(dates, delayed):
    return pd.DataFrame({"flight_date": pd.to_datetime(dates), TARGET: delayed})


def test_daily_delay_rate_assigns_boundary_dates():
    # 切分边界是闭区间：TRAIN_END 当天仍属训练，VALID_END 当天仍属验证
    table = daily_delay_rate(_clean([TRAIN_END, VALID_END, "2025-06-01"], [0, 1, 1]))
    assert table["split"].tolist() == ["train", "valid", "test"]


def test_daily_delay_rate_aggregates_same_day():
    table = daily_delay_rate(_clean(["2025-06-02"] * 3, [1, 1, 0]))
    assert table["flights"].tolist() == [3]
    assert table["delayed"].tolist() == [2]
    assert table["delay_rate"].tolist() == pytest.approx([2 / 3])


def test_split_summary_weights_by_flights_not_days():
    # 10 班延误 5 班（0.5）与 90 班延误 9 班（0.1）：按航班合并是 0.14，不能拿两天均值 0.3
    table = pd.DataFrame(
        {
            "flight_date": pd.to_datetime(["2024-07-01", "2024-07-05"]),
            "flights": [10, 90],
            "delayed": [5, 9],
            "delay_rate": [0.5, 0.1],
            "split": ["train", "train"],
        }
    )
    summary = split_summary(table)
    assert summary["days"].tolist() == [2]
    assert summary["flights"].tolist() == [100]
    assert summary["delay_rate"].tolist() == pytest.approx([0.14])
    assert summary["start"].iloc[0] == pd.Timestamp("2024-07-01")
    assert summary["end"].iloc[0] == pd.Timestamp("2024-07-05")


def test_split_summary_keeps_chronological_split_order_and_skips_missing():
    table = pd.DataFrame(
        {
            "flight_date": pd.to_datetime(["2025-06-03", "2025-05-06"]),
            "flights": [20, 30],
            "delayed": [4, 3],
            "delay_rate": [0.2, 0.1],
            "split": ["test", "valid"],
        }
    )
    summary = split_summary(table)
    assert summary["split"].tolist() == ["valid", "test"]


def test_plot_daily_delay_rate_writes_file(tmp_path):
    clean = _clean(
        ["2025-04-01", "2025-04-05", "2025-05-06", "2025-05-10", "2025-06-03"],
        [0, 1, 0, 1, 1],
    )
    table = daily_delay_rate(clean)
    path = plot_daily_delay_rate(table, tmp_path / "plots" / "daily_delay_rate.png")
    assert path.exists() and path.stat().st_size > 0


def test_plot_daily_delay_rate_does_not_modify_table(tmp_path):
    table = daily_delay_rate(_clean(["2025-04-01", "2025-05-06", "2025-06-03"], [0, 1, 1]))
    before = table.copy()
    plot_daily_delay_rate(table, tmp_path / "daily.png")
    pd.testing.assert_frame_equal(table, before)


def test_feature_group_maps_known_and_unknown():
    assert feature_group("inbound_delay") == "inbound_aircraft"
    assert feature_group("leg_of_day") == "inbound_aircraft"
    assert feature_group("origin_recent_dep_delay") == "airport_status"
    assert feature_group("origin_hour_flights") == "planned_scale"
    assert feature_group("dep_hour") == "schedule_time"
    assert feature_group("distance") == "route"
    assert feature_group("brand_new_feature") == "other"


def test_group_importance_sums_features_and_shares():
    table = pd.DataFrame(
        {
            "feature": ["inbound_delay", "inbound_sched_gap", "dep_hour", "day_of_week"],
            "importance_mean": [0.6, 0.2, 0.2, -0.1],
        }
    )
    groups = group_importance(table).set_index("group")
    assert groups.loc["inbound_aircraft", "importance_mean"] == pytest.approx(0.8)
    assert groups.loc["inbound_aircraft", "features"] == 2
    # 先按组合并再截断负值：schedule_time = 0.2 - 0.1 = 0.1，正重要性合计 0.9
    assert groups.loc["schedule_time", "importance_mean"] == pytest.approx(0.1)
    assert groups.loc["inbound_aircraft", "importance_share"] == pytest.approx(0.8 / 0.9)
    assert groups.loc["schedule_time", "importance_share"] == pytest.approx(0.1 / 0.9)


def test_group_importance_does_not_mutate_input():
    table = pd.DataFrame({"feature": ["inbound_delay", "distance"], "importance_mean": [0.3, 0.1]})
    before = table.copy()
    group_importance(table)
    pd.testing.assert_frame_equal(table, before)


def test_group_importance_without_positive_importance():
    table = pd.DataFrame({"feature": ["day_of_week", "is_weekend"], "importance_mean": [-0.2, -0.1]})
    groups = group_importance(table)
    assert (groups["importance_share"] == 0.0).all()
