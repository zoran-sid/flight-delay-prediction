"""错误分析：模型在哪些航司、机场、时段上表现差。维护：TYX。"""

from __future__ import annotations

import pandas as pd

from ..todo import pending


def slice_metrics(
    predictions: pd.DataFrame, clean: pd.DataFrame, key: str, model: str, split: str = "test", threshold: float = 0.5
) -> pd.DataFrame:
    """取预测表中指定模型和切分的行，按 flight_id 接上清洗表的 key 列，再按 key 分组统计。

    每个 key 取值一行，航班多的在前。列：
    key 本身、n 航班数、base_rate 实际延误率、mean_prob 平均预测概率、
    precision、recall（以 y_prob >= threshold 为预测延误；分母为 0 时记 0.0）。
    """
    pending("TYX", "slice_metrics 分片表现")
