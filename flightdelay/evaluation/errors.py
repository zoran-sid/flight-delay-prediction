"""错误分析：模型在哪些航司、机场、时段上表现差。维护：TYX。"""

from __future__ import annotations

import pandas as pd


def slice_metrics(
    predictions: pd.DataFrame, clean: pd.DataFrame, key: str, model: str, split: str = "test", threshold: float = 0.5
) -> pd.DataFrame:
    """取预测表中指定模型和切分的行，按 flight_id 接上清洗表的 key 列，再按 key 分组统计。

    每个 key 取值一行，航班多的在前。列：
    key 本身、n 航班数、base_rate 实际延误率、mean_prob 平均预测概率、
    precision、recall（以 y_prob >= threshold 为预测延误；分母为 0 时记 0.0）。
    """
    selected = predictions.loc[
        (predictions["model"] == model) & (predictions["split"] == split),
        ["flight_id", "y_true", "y_prob"],
    ]
    rows = selected.merge(clean[["flight_id", key]], on="flight_id", how="inner")
    rows["predicted_delay"] = rows["y_prob"] >= threshold
    rows["actual_delay"] = rows["y_true"] == 1
    rows["true_positive"] = rows["predicted_delay"] & rows["actual_delay"]

    summaries = []
    for value, group in rows.groupby(key, sort=False, dropna=False):
        true_positive = int(group["true_positive"].sum())
        predicted_positive = int(group["predicted_delay"].sum())
        actual_positive = int(group["actual_delay"].sum())
        summaries.append(
            {
                key: value,
                "n": len(group),
                "base_rate": float(group["actual_delay"].mean()),
                "mean_prob": float(group["y_prob"].mean()),
                "precision": true_positive / predicted_positive if predicted_positive else 0.0,
                "recall": true_positive / actual_positive if actual_positive else 0.0,
            }
        )

    columns = [key, "n", "base_rate", "mean_prob", "precision", "recall"]
    return (
        pd.DataFrame(summaries, columns=columns)
        .sort_values("n", ascending=False, kind="stable")
        .reset_index(drop=True)
    )
