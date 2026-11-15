"""指标的不确定性：换一批航班，PR-AUC 会在多大范围内波动。维护：TYX。"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from ..config import SEED


def bootstrap_ci(
    y_true, y_prob, metric=average_precision_score, n_boot: int = 200, level: float = 0.95, seed: int = SEED
) -> tuple[float, float]:
    """自助法置信区间：有放回地重抽与原样本等量的航班 n_boot 次，每次算 metric(y_true, y_prob)，
    取这些值的 (1−level)/2 和 (1+level)/2 分位数，返回 (low, high)。

    用 np.random.default_rng(seed) 抽样，保证结果可复现；重抽到只有一个类别的样本跳过。

    局限：这里按航班重抽，没有考虑同一天的航班会一起受天气影响，所以区间偏窄。
    测试期只有 8 天，结果在不同日子之间的波动见 slices_by_flight_date.csv，两者要一起报告。
    """
    actual = np.asarray(y_true)
    probability = np.asarray(y_prob)
    rng = np.random.default_rng(seed)
    scores = []

    for _ in range(n_boot):
        indices = rng.integers(0, len(actual), size=len(actual))
        sampled_actual = actual[indices]
        if np.unique(sampled_actual).size < 2:
            continue
        scores.append(metric(sampled_actual, probability[indices]))

    if not scores:
        return float("nan"), float("nan")

    tail = (1 - level) / 2
    low, high = np.quantile(scores, [tail, 1 - tail])
    return float(low), float(high)


def bootstrap_table(predictions: pd.DataFrame, n_boot: int = 200) -> pd.DataFrame:
    """每个（模型，切分）一行：model、split、pr_auc、ci_low、ci_high。"""
    rows = []
    for (model, split), group in predictions.groupby(["model", "split"], sort=True):
        low, high = bootstrap_ci(group["y_true"].to_numpy(), group["y_prob"].to_numpy(), n_boot=n_boot)
        point = average_precision_score(group["y_true"], group["y_prob"])
        rows.append({"model": model, "split": split, "pr_auc": point, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)
