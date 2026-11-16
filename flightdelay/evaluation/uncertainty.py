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


def day_bootstrap_ci(
    y_true,
    y_prob,
    flight_dates,
    metric=average_precision_score,
    n_boot: int = 200,
    level: float = 0.95,
    seed: int = SEED,
) -> tuple[float, float]:
    """按 flight_date 有放回抽整日航班，返回 metric 的分位数区间。

    每次抽取与原数据相同数量的日期；同一日期重复抽中时，该日全部航班也重复计入。
    指标按抽中航班汇总，不是每日指标的简单平均。单类别重抽跳过。
    """
    actual = np.asarray(y_true)
    probability = np.asarray(y_prob, dtype="float64")
    dates = pd.to_datetime(pd.Series(flight_dates), errors="raise")
    if not (len(actual) == len(probability) == len(dates)):
        raise ValueError("y_true、y_prob 与 flight_dates 长度必须相同")
    if len(actual) == 0 or dates.isna().any():
        raise ValueError("日级 bootstrap 需要非空且日期完整的航班")
    if n_boot < 1 or not 0 < level < 1:
        raise ValueError("n_boot 必须为正数，level 必须在 0 与 1 之间")

    day_codes, unique_days = pd.factorize(dates.dt.normalize(), sort=True)
    indices_by_day = [np.flatnonzero(day_codes == code) for code in range(len(unique_days))]
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n_boot):
        selected_days = rng.integers(0, len(indices_by_day), size=len(indices_by_day))
        indices = np.concatenate([indices_by_day[day] for day in selected_days])
        if np.unique(actual[indices]).size < 2:
            continue
        scores.append(metric(actual[indices], probability[indices]))

    if not scores:
        return float("nan"), float("nan")
    tail = (1 - level) / 2
    low, high = np.quantile(scores, [tail, 1 - tail])
    return float(low), float(high)


def paired_pr_auc_ci(
    predictions: pd.DataFrame,
    clean: pd.DataFrame,
    model_a: str,
    model_b: str,
    split: str,
    n_boot: int = 200,
    level: float = 0.95,
    seed: int = SEED,
) -> tuple[float, float]:
    """用相同的 flight_date 抽样，返回 model_a - model_b 的 PR-AUC 区间。

    两模型必须覆盖完全相同的 flight_id，且标签和日期必须一致；不完整配对会报错。
    """
    rows = predictions.loc[
        (predictions["split"] == split) & predictions["model"].isin([model_a, model_b]),
        ["flight_id", "model", "y_true", "y_prob"],
    ]
    left = rows.loc[rows["model"] == model_a, ["flight_id", "y_true", "y_prob"]]
    right = rows.loc[rows["model"] == model_b, ["flight_id", "y_true", "y_prob"]]
    if n_boot < 1 or not 0 < level < 1:
        raise ValueError("n_boot 必须为正数，level 必须在 0 与 1 之间")
    if left.empty or right.empty:
        raise ValueError("配对比较需要两个模型在该切分均有预测")
    if left["flight_id"].duplicated().any() or right["flight_id"].duplicated().any():
        raise ValueError("配对比较要求每个模型的 flight_id 唯一")
    if set(left["flight_id"]) != set(right["flight_id"]):
        raise ValueError("模型预测缺少配对 flight_id")

    paired = left.merge(right, on="flight_id", how="inner", suffixes=("_a", "_b"), validate="one_to_one")
    if not paired["y_true_a"].equals(paired["y_true_b"]):
        raise ValueError("同一 flight_id 的模型标签不一致")
    dates = clean[["flight_id", "flight_date"]]
    paired = paired.merge(dates, on="flight_id", how="left", validate="one_to_one")
    if paired["flight_date"].isna().any():
        raise ValueError("清洗表缺少配对航班的 flight_date")

    actual = paired["y_true_a"].to_numpy()
    probability_a = paired["y_prob_a"].to_numpy()
    probability_b = paired["y_prob_b"].to_numpy()
    date_values = paired["flight_date"]
    if np.unique(actual).size < 2:
        return float("nan"), float("nan")

    day_codes, unique_days = pd.factorize(pd.to_datetime(date_values).dt.normalize(), sort=True)
    indices_by_day = [np.flatnonzero(day_codes == code) for code in range(len(unique_days))]
    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(n_boot):
        selected_days = rng.integers(0, len(indices_by_day), size=len(indices_by_day))
        indices = np.concatenate([indices_by_day[day] for day in selected_days])
        sampled_actual = actual[indices]
        if np.unique(sampled_actual).size < 2:
            continue
        score_a = average_precision_score(sampled_actual, probability_a[indices])
        score_b = average_precision_score(sampled_actual, probability_b[indices])
        differences.append(score_a - score_b)

    if not differences:
        return float("nan"), float("nan")
    tail = (1 - level) / 2
    low, high = np.quantile(differences, [tail, 1 - tail])
    return float(low), float(high)
