"""把延误概率变成“提醒 / 不提醒”的决定：阈值按两类错误的代价来选。维护：TYX。"""

from __future__ import annotations

import numpy as np

# 漏报（延误了但没提醒）和误报（提醒了但没延误）的相对代价。取值的理由写在 reports/tyx/summary.md。
COST_FALSE_NEGATIVE = 5.0
COST_FALSE_POSITIVE = 1.0


def expected_cost(
    y_true, y_prob, threshold: float, cost_fn: float = COST_FALSE_NEGATIVE, cost_fp: float = COST_FALSE_POSITIVE
) -> float:
    """平均每个航班的代价 = (漏报数 · cost_fn + 误报数 · cost_fp) / 航班数。y_prob >= threshold 视为预测延误。"""
    actual = np.asarray(y_true)
    predicted = np.asarray(y_prob) >= threshold
    false_negatives = np.count_nonzero((actual == 1) & ~predicted)
    false_positives = np.count_nonzero((actual == 0) & predicted)
    return float((false_negatives * cost_fn + false_positives * cost_fp) / len(actual))


def choose_threshold(
    y_true, y_prob, cost_fn: float = COST_FALSE_NEGATIVE, cost_fp: float = COST_FALSE_POSITIVE
) -> float:
    """在 0.01, 0.02, …, 0.99 中选 expected_cost 最小的阈值；代价相同时取最小的阈值。

    只在验证期上调用；测试期用选好的阈值报告一次，不再调整。
    """
    best_threshold = 0.01
    best_cost = expected_cost(y_true, y_prob, best_threshold, cost_fn, cost_fp)
    for step in range(2, 100):
        threshold = step / 100
        cost = expected_cost(y_true, y_prob, threshold, cost_fn, cost_fp)
        if cost < best_cost:
            best_threshold = threshold
            best_cost = cost
    return best_threshold
