"""五月分日校准诊断。结果仅用于分析，不替换正式流水线模型。"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from ..config import SEED
from .metrics import score
from .threshold import choose_threshold, expected_cost


def calibration_validation_table(
    predictions: pd.DataFrame,
    clean: pd.DataFrame,
    model: str,
    cost_fn: float = 5.0,
    cost_fp: float = 1.0,
) -> pd.DataFrame:
    """前四个五月有效日期拟合映射，后四日比较原始/isotonic/sigmoid 概率。

    阈值只在后四个五月日期上选取；六月数据完全不参与本诊断。原始预测列不变。
    """
    valid = predictions.loc[
        (predictions["model"] == model) & (predictions["split"] == "valid"),
        ["flight_id", "y_true", "y_prob"],
    ].merge(clean[["flight_id", "flight_date"]], on="flight_id", how="left", validate="one_to_one")
    if valid["flight_date"].isna().any():
        raise ValueError("五月校准诊断需要每个预测航班的 flight_date")
    valid["flight_date"] = pd.to_datetime(valid["flight_date"]).dt.normalize()
    days = np.sort(valid["flight_date"].unique())
    if len(days) < 8:
        raise ValueError("五月校准诊断至少需要 8 个抽样日")
    fit_days, evaluation_days = days[:4], days[-4:]
    fit = valid.loc[valid["flight_date"].isin(fit_days)]
    evaluation = valid.loc[valid["flight_date"].isin(evaluation_days)]
    if fit["y_true"].nunique() < 2:
        raise ValueError("五月前四个拟合日必须同时含正负标签")

    fit_probability = fit["y_prob"].to_numpy(dtype="float64")
    evaluation_probability = evaluation["y_prob"].to_numpy(dtype="float64")
    fit_actual = fit["y_true"].to_numpy()
    evaluation_actual = evaluation["y_true"].to_numpy()
    clipped_fit = np.clip(fit_probability, 1e-6, 1 - 1e-6)
    clipped_evaluation = np.clip(evaluation_probability, 1e-6, 1 - 1e-6)
    fit_logit = np.log(clipped_fit / (1 - clipped_fit)).reshape(-1, 1)
    evaluation_logit = np.log(clipped_evaluation / (1 - clipped_evaluation)).reshape(-1, 1)

    isotonic = IsotonicRegression(out_of_bounds="clip").fit(fit_probability, fit_actual)
    sigmoid = LogisticRegression(random_state=SEED, solver="lbfgs").fit(fit_logit, fit_actual)
    candidates = {
        "raw": evaluation_probability,
        "isotonic": isotonic.predict(evaluation_probability),
        "sigmoid": sigmoid.predict_proba(evaluation_logit)[:, 1],
    }
    rows = []
    for method, probability in candidates.items():
        threshold = choose_threshold(evaluation_actual, probability, cost_fn, cost_fp)
        metrics = score(evaluation_actual, probability, threshold)
        rows.append(
            {
                "model": model,
                "method": method,
                "fit_n": len(fit),
                "evaluation_n": len(evaluation),
                "fit_date_start": pd.Timestamp(fit_days[0]).date().isoformat(),
                "fit_date_end": pd.Timestamp(fit_days[-1]).date().isoformat(),
                "evaluation_date_start": pd.Timestamp(evaluation_days[0]).date().isoformat(),
                "evaluation_date_end": pd.Timestamp(evaluation_days[-1]).date().isoformat(),
                "pr_auc": metrics["pr_auc"],
                "roc_auc": metrics["roc_auc"],
                "brier": metrics["brier"],
                "threshold": threshold,
                "mean_cost": expected_cost(evaluation_actual, probability, threshold, cost_fn, cost_fp),
                "precision": metrics["precision"],
                "recall": metrics["recall"],
            }
        )
    return pd.DataFrame(rows)