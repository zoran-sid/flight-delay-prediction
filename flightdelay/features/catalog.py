"""特征目录：每个特征属于哪一组、是否用到延误结果、含义。维护：ZC。

新增特征时在 CATALOG 里加一行，否则 feature_catalog 会报错（features 阶段也会失败）。
"""

from __future__ import annotations

import pandas as pd

from ..schema import feature_columns

# 特征名 → (组, 是否用到事后字段, 含义)。用到事后字段的特征只能使用预测时点之前已经发生的事
CATALOG = {
    "dep_hour": ("time", False, "计划起飞小时（当地时间，0–23）"),
    "dep_minute_of_day": ("time", False, "计划起飞时刻距当天 0 点的分钟数"),
    "day_of_week": ("time", False, "星期几（1 = 周一 … 7 = 周日）"),
    "is_weekend": ("time", False, "是否周六或周日"),
    "distance": ("schedule", False, "航线距离（英里）"),
    "crs_elapsed_time": ("schedule", False, "计划飞行时长（分钟），缺失时取中位数"),
    "carrier_share": ("schedule", False, "该航司占同一抽样日原始计划航班的份额（context 路径）"),
    "origin_share": ("schedule", False, "出发机场占同一抽样日原始计划航班的份额（context 路径）"),
    "dest_share": ("schedule", False, "到达机场占同一抽样日原始计划航班的份额（context 路径）"),
    "origin_hour_flights": ("congestion", False, "同一出发机场完整当地日期小时内的计划航班数（context 路径）"),
    "dest_hour_flights": ("congestion", False, "同一到达机场完整当地日期小时内的计划航班数（context 路径）"),
    "leg_of_day": ("inbound", False, "该飞机当天的第几个计划航段"),
    "tail_flights_that_day": ("inbound", False, "该飞机当天的计划航段总数"),
    "inbound_state": ("inbound", True, "预测时点上一段的状态：0 无上一段，1 未起飞，2 在途，3 已到达"),
    "inbound_delay": ("inbound", True, "预测时点已知的上一段延误分钟数（到达延误、起飞延误或已经晚了多久）"),
    "inbound_sched_gap": ("inbound", False, "上一段计划到达与本航班计划起飞之间的分钟数"),
    "origin_recent_departures": ("status", True, "预测时点前 3 小时内出发机场实际起飞的航班数"),
    "origin_recent_dep_delay": ("status", True, "这些航班的平均起飞延误分钟数（提前按 0 计）"),
    "origin_recent_late_share": ("status", True, "这些航班中起飞延误 15 分钟以上的比例"),
    "origin_overdue_departures": ("status", True, "预测时点出发机场按计划该飞而未飞的航班数"),
}


def feature_catalog(features: pd.DataFrame) -> pd.DataFrame:
    """特征表中每个特征一行：feature、group、uses_outcomes、description。"""
    columns = feature_columns(features)
    unknown = [name for name in columns if name not in CATALOG]
    if unknown:
        raise KeyError(f"特征目录 CATALOG 缺少：{', '.join(unknown)}")
    rows = [(name, *CATALOG[name]) for name in columns]
    return pd.DataFrame(rows, columns=["feature", "group", "uses_outcomes", "description"])
