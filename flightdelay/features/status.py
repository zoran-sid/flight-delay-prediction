"""机场近况特征：预测时点之前，出发机场的航班延误得厉害吗。维护：TYX。

天气、流量控制会让一个机场在一段时间内的航班普遍延误，所以“刚刚起飞的那些航班延误了多少”
对接下来的航班很有预示作用。只能用预测时点 T 之前已经实际起飞的航班。
"""

from __future__ import annotations

import pandas as pd

from ..config import LEAD_MINUTES, STATUS_WINDOW_MINUTES  # noqa: F401  （实现时会用到）
from ..todo import pending

STATUS_COLUMNS = [
    "origin_recent_departures",
    "origin_recent_dep_delay",
    "origin_recent_late_share",
    "origin_overdue_departures",
]


def airport_status_features(clean: pd.DataFrame) -> pd.DataFrame:
    """返回与 clean 行数、索引相同的表，列为 STATUS_COLUMNS。

    记 T = 本航班 crs_dep_ts − LEAD_MINUTES 分钟。只看与本航班 origin 相同、flight_date 相同的航班
    （同一个机场，时钟一致，可以直接比较）。

    “最近起飞的航班” = 其中 T − STATUS_WINDOW_MINUTES 分钟 <= act_dep_ts < T 的航班：
        origin_recent_departures   这些航班的数量
        origin_recent_dep_delay    它们的 max(dep_delay, 0) 的平均值；没有这样的航班时取 0
        origin_recent_late_share   其中 dep_delay >= 15 的比例；没有这样的航班时取 0
    积压：
        origin_overdue_departures  max(0, 计划起飞 crs_dep_ts < T − 15 分钟的航班数 − 实际起飞 act_dep_ts < T 的航班数)
                                   即按计划早该飞走、到 T 还没飞走的大致数量

    全量 176 万行应在两分钟内算完：按 (origin, flight_date) 分组，组内把 act_dep_ts 排序后
    用 np.searchsorted 和累计和求窗口内的个数与总和，不要逐行筛选。
    """
    pending("TYX", "airport_status_features 机场近况特征")
