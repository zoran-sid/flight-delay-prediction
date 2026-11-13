"""评价指标。维护：TYX。

延误航班是少数类，所以以 PR-AUC 为主指标；准确率在这里没有参考价值，不报告。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_recall_fscore_support,
    roc_auc_score,
)


def score(y_true, y_prob, threshold: float = 0.5) -> dict:
    """一组预测的指标。y_true 只有一个类别时，PR-AUC 和 ROC-AUC 为 NaN。"""
    y_true, y_prob = np.asarray(y_true), np.asarray(y_prob, dtype="float64")
    both_classes = len(np.unique(y_true)) == 2
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_prob >= threshold, average="binary", zero_division=0
    )
    return {
        "n": int(len(y_true)),
        "base_rate": float(y_true.mean()),
        "pr_auc": float(average_precision_score(y_true, y_prob)) if both_classes else float("nan"),
        "roc_auc": float(roc_auc_score(y_true, y_prob)) if both_classes else float("nan"),
        "brier": float(brier_score_loss(y_true, y_prob)),
        "threshold": float(threshold),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
    }


def score_predictions(predictions: pd.DataFrame, threshold: float = 0.5) -> pd.DataFrame:
    """预测表 → 每个（模型，切分）一行的指标表。"""
    rows = [
        {"model": model, "split": split, **score(group["y_true"], group["y_prob"], threshold)}
        for (model, split), group in predictions.groupby(["model", "split"], sort=True)
    ]
    return pd.DataFrame(rows)
