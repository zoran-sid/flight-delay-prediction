"""把延误概率变成“提醒 / 不提醒”的决定：阈值按两类错误的代价来选。维护：TYX。"""

from __future__ import annotations

import numpy as np
import pandas as pd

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


def decision_metrics(y_true, y_prob, threshold: float, cost_fn: float, cost_fp: float) -> dict:
    """汇总提醒、漏报、误报及代价；计数密度按每千航班报告，平均代价按每航班报告。

    precision、recall 在分母为零时定义为 0.0，避免空提醒或无正例时产生未定义值。
    """
    actual = np.asarray(y_true)
    predicted = np.asarray(y_prob) >= threshold
    true_positive = int(np.count_nonzero((actual == 1) & predicted))
    false_negative = int(np.count_nonzero((actual == 1) & ~predicted))
    false_positive = int(np.count_nonzero((actual == 0) & predicted))
    alerts = int(predicted.sum())
    total = len(actual)
    return {
        "alerts_per_1000": alerts / total * 1000 if total else 0.0,
        "false_negatives_per_1000": false_negative / total * 1000 if total else 0.0,
        "false_positives_per_1000": false_positive / total * 1000 if total else 0.0,
        "mean_cost": (false_negative * cost_fn + false_positive * cost_fp) / total if total else 0.0,
        "precision": true_positive / alerts if alerts else 0.0,
        "recall": true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 0.0,
    }


def cost_sensitivity_table(predictions: pd.DataFrame) -> pd.DataFrame:
    """固定 FN:FP 为 1:1、2:1、5:1、10:1，验证期选阈值并评估各切分。

    `always-alert` 与 `never-alert` 是固定策略，不调阈值；其它模型（含 prior/hour_rate）
    分别按验证期最小平均代价选阈值。测试期只应用阈值，不参与选择。
    """
    ratios = (1.0, 2.0, 5.0, 10.0)
    models = sorted(predictions["model"].unique())
    rows = []
    for ratio in ratios:
        for model in models:
            valid = predictions.loc[
                (predictions["model"] == model) & (predictions["split"] == "valid")
            ]
            threshold = choose_threshold(
                valid["y_true"].to_numpy(), valid["y_prob"].to_numpy(), cost_fn=ratio, cost_fp=1.0
            )
            for split in ("valid", "test"):
                selected = predictions.loc[
                    (predictions["model"] == model) & (predictions["split"] == split)
                ]
                rows.append(
                    {
                        "strategy": model,
                        "split": split,
                        "cost_fn": ratio,
                        "cost_fp": 1.0,
                        "threshold": threshold,
                        **decision_metrics(
                            selected["y_true"].to_numpy(),
                            selected["y_prob"].to_numpy(),
                            threshold,
                            ratio,
                            1.0,
                        ),
                    }
                )

        for strategy, threshold in (("always-alert", 0.0), ("never-alert", 1.0 + np.finfo(float).eps)):
            for split in ("valid", "test"):
                selected = predictions.loc[predictions["split"] == split]
                probability = np.full(len(selected), 1.0 if strategy == "always-alert" else 0.0)
                rows.append(
                    {
                        "strategy": strategy,
                        "split": split,
                        "cost_fn": ratio,
                        "cost_fp": 1.0,
                        "threshold": threshold,
                        **decision_metrics(selected["y_true"].to_numpy(), probability, threshold, ratio, 1.0),
                    }
                )

    return pd.DataFrame(rows)
