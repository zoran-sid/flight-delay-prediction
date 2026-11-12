"""飞机轮转特征：这是这架飞机当天的第几段。只用计划信息。维护：TYX。

延误会沿着同一架飞机的后续航段传下去，所以越靠后的航段越容易晚点。
"""

from __future__ import annotations

import pandas as pd

from ..todo import pending


def rotation_features(clean: pd.DataFrame) -> pd.DataFrame:
    """返回与 clean 行数、索引相同的表，两列（整数）：

    leg_of_day             该航班是同一 tail_number 在同一 flight_date 的第几段（按 crs_dep_ts 排序，从 1 开始）
    tail_flights_that_day  该飞机当天计划的航段总数

    tail_number 缺失的航班两列都取 1。crs_dep_ts 是各机场的当地时间，跨时区时排序可能有少量误差，
    在特征说明里写明这一近似即可。
    """
    pending("TYX", "rotation_features 飞机轮转特征")
