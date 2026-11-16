"""错误分析：模型在哪些航司、机场、时段上表现差。维护：TYX。"""

from __future__ import annotations

import pandas as pd

SCHEDULE_FIELDS = (
    "carrier",
    "origin",
    "dest",
    "crs_dep_ts",
    "crs_arr_ts",
    "crs_elapsed_time",
    "distance",
)
KNOWN_STATUS_FIELDS = (
    "inbound_state",
    "inbound_delay",
    "inbound_sched_gap",
    "origin_recent_departures",
    "origin_recent_dep_delay",
    "origin_recent_late_share",
    "origin_overdue_departures",
)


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


def failure_cases(
    predictions: pd.DataFrame,
    clean: pd.DataFrame,
    features: pd.DataFrame,
    model: str,
    threshold: float,
    top_n: int = 3,
) -> pd.DataFrame:
    """按 split 和误差类型取 flight_id 最小的前 top_n 个案例。

    附带 T−2h 预测时点、计划字段和特征表中已有的当时可知状态，不推断延误原因。
    """
    schedule_fields = [name for name in SCHEDULE_FIELDS if name in clean.columns]
    status_fields = [name for name in KNOWN_STATUS_FIELDS if name in features.columns]
    rows = predictions.loc[
        (predictions["model"] == model) & predictions["split"].isin(["valid", "test"]),
        ["flight_id", "split", "y_true", "y_prob"],
    ].copy()
    rows["predicted_delay"] = rows["y_prob"] >= threshold
    rows["error_type"] = ""
    rows.loc[(rows["predicted_delay"]) & (rows["y_true"] == 0), "error_type"] = "false_positive"
    rows.loc[(~rows["predicted_delay"]) & (rows["y_true"] == 1), "error_type"] = "false_negative"
    rows = rows.loc[rows["error_type"] != ""].sort_values("flight_id", kind="stable")

    selected = []
    for (split, error_type), group in rows.groupby(["split", "error_type"], sort=True):
        sample = group.head(top_n).copy()
        sample["rank"] = range(1, len(sample) + 1)
        selected.append(sample)
    columns = [
        "split",
        "error_type",
        "rank",
        "flight_id",
        "threshold",
        "prediction_time_t_minus_120",
        "y_prob",
        "y_true",
        "predicted_delay",
        *schedule_fields,
        *status_fields,
    ]
    if not selected:
        return pd.DataFrame(columns=columns)

    cases = pd.concat(selected, ignore_index=True)
    cases["threshold"] = threshold
    cases = cases.merge(clean[["flight_id", *schedule_fields]], on="flight_id", how="left", validate="many_to_one")
    cases = cases.merge(features[["flight_id", *status_fields]], on="flight_id", how="left", validate="many_to_one")
    cases["prediction_time_t_minus_120"] = pd.to_datetime(cases["crs_dep_ts"]) - pd.Timedelta(minutes=120)
    return cases[columns].sort_values(["split", "error_type", "rank"], kind="stable").reset_index(drop=True)
