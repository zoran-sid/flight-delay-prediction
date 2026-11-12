"""特征目录：每个特征属于哪一组、是否用到延误结果、含义。维护：TYX。

新增特征时在 CATALOG 里加一行，否则 feature_catalog 会报错（features 阶段也会失败）。
"""

from __future__ import annotations

import pandas as pd

from ..schema import feature_columns

# 特征名 → (组, 是否用到延误结果, 含义)
CATALOG = {
    "dep_hour": ("time", False, "计划起飞小时（当地时间，0–23）"),
    "dep_minute_of_day": ("time", False, "计划起飞时刻距当天 0 点的分钟数"),
    "day_of_week": ("time", False, "星期几（1 = 周一 … 7 = 周日）"),
    "is_weekend": ("time", False, "是否周六或周日"),
    "distance": ("schedule", False, "航线距离（英里）"),
    "crs_elapsed_time": ("schedule", False, "计划飞行时长（分钟），缺失时取中位数"),
    "carrier_share": ("schedule", False, "该航司占全部计划航班的份额"),
    "origin_share": ("schedule", False, "出发机场占全部计划航班的份额"),
    "dest_share": ("schedule", False, "到达机场占全部计划航班的份额"),
    "origin_hour_flights": ("congestion", False, "同一天同一出发机场同一小时的计划起飞航班数"),
    "dest_hour_flights": ("congestion", False, "同一天同一到达机场同一小时的计划到达航班数"),
    "carrier_hist_rate": ("history", True, "该航司在此前各天的平滑延误率"),
    "origin_hist_rate": ("history", True, "出发机场在此前各天的平滑延误率"),
    "dest_hist_rate": ("history", True, "到达机场在此前各天的平滑延误率"),
    "leg_of_day": ("rotation", False, "该飞机当天的第几个计划航段"),
    "tail_flights_that_day": ("rotation", False, "该飞机当天的计划航段总数"),
}


def feature_catalog(features: pd.DataFrame) -> pd.DataFrame:
    """特征表中每个特征一行：feature、group、uses_outcomes、description。"""
    columns = feature_columns(features)
    unknown = [name for name in columns if name not in CATALOG]
    if unknown:
        raise KeyError(f"特征目录 CATALOG 缺少：{', '.join(unknown)}")
    rows = [(name, *CATALOG[name]) for name in columns]
    return pd.DataFrame(rows, columns=["feature", "group", "uses_outcomes", "description"])
