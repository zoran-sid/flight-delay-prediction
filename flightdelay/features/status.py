"""机场近况特征：预测时点之前，出发机场的航班延误得厉害吗。维护：ZC。

天气、流量控制会让一个机场在一段时间内的航班普遍延误，所以“刚刚起飞的那些航班延误了多少”
对接下来的航班很有预示作用。只能用预测时点 T 之前已经实际起飞的航班。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import LEAD_MINUTES, STATUS_WINDOW_MINUTES

LATE_MINUTES = 15  # 起飞延误不少于这么多分钟算“延误”
OVERDUE_GRACE_MINUTES = 15  # 计划起飞时刻早于 T 这么多分钟还没飞，才算积压


def _seconds(timestamps: pd.Series) -> np.ndarray:
    """时间戳 → 整数秒，方便用 searchsorted 比较。"""
    return timestamps.to_numpy().astype("datetime64[s]").astype("int64")

STATUS_COLUMNS = [
    "origin_recent_departures",
    "origin_recent_dep_delay",
    "origin_recent_late_share",
    "origin_overdue_departures",
]


def airport_status_features(clean: pd.DataFrame, lead_minutes: int = LEAD_MINUTES) -> pd.DataFrame:
    """返回与 clean 行数、索引相同的表，列为 STATUS_COLUMNS。

    记 T = 本航班 crs_dep_ts − lead_minutes 分钟（默认是全组约定的 LEAD_MINUTES）。只看与本航班 origin 相同、flight_date 相同的航班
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
    actual, scheduled = _seconds(clean["act_dep_ts"]), _seconds(clean["crs_dep_ts"])
    prediction_time = scheduled - lead_minutes * 60
    delay = clean["dep_delay"].clip(lower=0).to_numpy(dtype="float64")
    late = (clean["dep_delay"] >= LATE_MINUTES).to_numpy(dtype="float64")
    result = np.zeros((len(clean), len(STATUS_COLUMNS)))

    airport_day = clean["origin"].astype(str) + clean["flight_date"].dt.strftime("%Y%m%d")
    for rows in airport_day.groupby(airport_day.to_numpy()).indices.values():
        # 这个机场这一天的航班按实际起飞时刻排序；前缀和让“某个时间窗内的总和”变成两次查表
        order = np.argsort(actual[rows], kind="stable")
        departed_at = actual[rows][order]
        delay_before = np.concatenate([[0.0], np.cumsum(delay[rows][order])])
        late_before = np.concatenate([[0.0], np.cumsum(late[rows][order])])

        t = prediction_time[rows]
        departed = np.searchsorted(departed_at, t, side="left")  # 实际起飞 < T 的航班数
        too_old = np.searchsorted(departed_at, t - STATUS_WINDOW_MINUTES * 60, side="left")  # 早于时间窗的
        recent = departed - too_old
        should_have_left = np.searchsorted(np.sort(scheduled[rows]), t - OVERDUE_GRACE_MINUTES * 60, side="left")

        some = np.maximum(recent, 1)  # 避免除以 0；recent 为 0 时分子也是 0
        result[rows, 0] = recent
        result[rows, 1] = (delay_before[departed] - delay_before[too_old]) / some
        result[rows, 2] = (late_before[departed] - late_before[too_old]) / some
        result[rows, 3] = np.maximum(should_have_left - departed, 0)

    block = pd.DataFrame(result, index=clean.index, columns=STATUS_COLUMNS)
    return block.astype({"origin_recent_departures": "int64", "origin_overdue_departures": "int64"})
