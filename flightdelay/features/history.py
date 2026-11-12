"""历史延误率特征：这个航司 / 机场过去的延误情况。维护：TYX。

这是唯一用到延误结果的特征组，也是最容易泄漏的地方：
一个航班的特征只能用 **flight_date 严格早于它当天** 的航班（tests/integration/test_leakage.py 会检查）。
"""

from __future__ import annotations

import pandas as pd

from ..todo import pending

HISTORY_KEYS = ("carrier", "origin", "dest")


def history_features(clean: pd.DataFrame, prior_weight: float = 20.0, default_rate: float = 0.2) -> pd.DataFrame:
    """返回与 clean 行数、索引相同的表，三列：carrier_hist_rate、origin_hist_rate、dest_hist_rate。

    对某个航班和某个 key（如 carrier），只看日期严格早于它当天的航班：
        n = 其中与它 key 取值相同的航班数，d = 其中延误的航班数，
        g = 这些更早航班的总体延误率，
        特征 = (d + prior_weight · g) / (n + prior_weight)
    即向总体延误率收缩的平滑延误率：历史少的航司或机场不会得到极端值，没有历史的取值得到 g。
    数据中最早一天的航班没有任何历史，特征取 default_rate。
    """
    pending("TYX", "history_features 历史延误率特征")
