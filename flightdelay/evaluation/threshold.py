"""把延误概率变成“提醒 / 不提醒”的决定：阈值按两类错误的代价来选。维护：TYX。"""

from __future__ import annotations

from ..todo import pending

# 漏报（延误了但没提醒）和误报（提醒了但没延误）的相对代价。取值的理由写在 reports/tyx/summary.md。
COST_FALSE_NEGATIVE = 5.0
COST_FALSE_POSITIVE = 1.0


def expected_cost(
    y_true, y_prob, threshold: float, cost_fn: float = COST_FALSE_NEGATIVE, cost_fp: float = COST_FALSE_POSITIVE
) -> float:
    """平均每个航班的代价 = (漏报数 · cost_fn + 误报数 · cost_fp) / 航班数。y_prob >= threshold 视为预测延误。"""
    pending("TYX", "expected_cost 平均代价")


def choose_threshold(
    y_true, y_prob, cost_fn: float = COST_FALSE_NEGATIVE, cost_fp: float = COST_FALSE_POSITIVE
) -> float:
    """在 0.01, 0.02, …, 0.99 中选 expected_cost 最小的阈值；代价相同时取最小的阈值。

    只在验证期上调用；测试期用选好的阈值报告一次，不再调整。
    """
    pending("TYX", "choose_threshold 按代价选阈值")
