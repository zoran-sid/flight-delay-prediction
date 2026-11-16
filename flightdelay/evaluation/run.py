"""evaluate 阶段入口：读预测表，写指标表、置信区间、阈值结果、分片表现和模型对比图。维护：TYX。"""

from __future__ import annotations

import pandas as pd
import hashlib
import json

from ..config import SEED, Workspace
from ..plotting import COLORS, new_figure, save_figure
from ..schema import validate_predictions
from ..todo import attempt
from .calibration import calibration_validation_table
from .errors import failure_cases, slice_metrics
from .metrics import score, score_predictions
from .threshold import choose_threshold, cost_sensitivity_table
from .uncertainty import bootstrap_table, day_bootstrap_ci, paired_pr_auc_ci

SLICE_KEYS = ("carrier", "origin", "flight_date")  # 按天分片可以看出结果在不同日子之间波动多大


def plot_pr_auc(metrics: pd.DataFrame, path) -> None:
    """各模型在测试集上的 PR-AUC；虚线是延误率，即随机排序能得到的 PR-AUC。"""
    test = metrics[metrics["split"] == "test"].sort_values("pr_auc")
    fig, ax = new_figure()
    ax.barh(test["model"], test["pr_auc"], color=COLORS["primary"])
    if not test.empty:
        base = float(test["base_rate"].iloc[0])
        ax.axvline(base, color=COLORS["muted"], linestyle="--", label=f"delay rate {base:.1%}")
        ax.legend(frameon=False)
    ax.set_xlabel("PR-AUC on the test period")
    ax.set_title("Model comparison")
    save_figure(fig, path)


def best_model(metrics: pd.DataFrame) -> str:
    """验证期 PR-AUC 最高的模型（模型选择只看验证期，不看测试期）。

    校准版本（_cal）用验证期的标签校准过，它在验证期的指标偏乐观，所以不参与比较。
    """
    valid = metrics[(metrics["split"] == "valid") & ~metrics["model"].str.endswith("_cal")]
    return str(valid.sort_values("pr_auc", ascending=False)["model"].iloc[0])


def metrics_at_chosen_threshold(predictions: pd.DataFrame) -> pd.DataFrame | None:
    """每个模型：在验证期选阈值，再用这个阈值在测试期算一次指标。"""
    rows = []
    for model, group in predictions.groupby("model", sort=True):
        valid, test = group[group["split"] == "valid"], group[group["split"] == "test"]
        threshold = attempt(choose_threshold, valid["y_true"].to_numpy(), valid["y_prob"].to_numpy())
        if threshold is None:
            return None
        rows.append({"model": model, "split": "test", **score(test["y_true"], test["y_prob"], threshold)})
    return pd.DataFrame(rows)


def chosen_threshold(predictions: pd.DataFrame, model: str) -> float:
    """指定模型在验证期按代价选出的阈值；choose_threshold 未实现时用 0.5。"""
    valid = predictions[(predictions["model"] == model) & (predictions["split"] == "valid")]
    threshold = attempt(choose_threshold, valid["y_true"].to_numpy(), valid["y_prob"].to_numpy())
    return 0.5 if threshold is None else float(threshold)


def run(ws: Workspace) -> None:
    predictions = validate_predictions(pd.read_parquet(ws.predictions_path))
    metrics = score_predictions(predictions)
    metrics.to_csv(ws.metrics_path, index=False)
    out = ws.report_dir("tyx")
    metrics.to_csv(out / "metrics.csv", index=False)
    plot_pr_auc(metrics, out / "pr_auc_by_model.png")

    clean = pd.read_parquet(ws.clean_path)
    features = pd.read_parquet(ws.features_path)
    chosen = best_model(metrics)
    threshold = chosen_threshold(predictions, chosen)
    date_lookup = clean[["flight_id", "flight_date"]]
    day_rows = []
    for (model, split), group in predictions.groupby(["model", "split"], sort=True):
        dated = group.merge(date_lookup, on="flight_id", how="left", validate="one_to_one")
        low, high = day_bootstrap_ci(
            dated["y_true"], dated["y_prob"], dated["flight_date"]
        )
        day_rows.append(
            {
                "model": model,
                "split": split,
                "n_days": dated["flight_date"].nunique(),
                "pr_auc": score(dated["y_true"], dated["y_prob"])["pr_auc"],
                "ci_low": low,
                "ci_high": high,
            }
        )

    comparison_models = sorted(
        model for model in predictions["model"].unique() if model != chosen and not model.endswith("_cal")
    )
    paired_rows = []
    for split in ("valid", "test"):
        for comparison in comparison_models:
            low, high = paired_pr_auc_ci(predictions, clean, chosen, comparison, split)
            paired = predictions.loc[
                (predictions["split"] == split) & predictions["model"].isin([chosen, comparison])
            ].pivot(index="flight_id", columns="model", values=["y_true", "y_prob"])
            point_difference = score(paired[("y_true", chosen)], paired[("y_prob", chosen)])["pr_auc"] - score(
                paired[("y_true", comparison)], paired[("y_prob", comparison)]
            )["pr_auc"]
            paired_rows.append(
                {
                    "model_a": chosen,
                    "model_b": comparison,
                    "split": split,
                    "pr_auc_difference": point_difference,
                    "ci_low": low,
                    "ci_high": high,
                }
            )

    tables = {
        "metrics_ci": attempt(bootstrap_table, predictions),
        "metrics_day_ci": pd.DataFrame(day_rows),
        "paired_pr_auc_ci": pd.DataFrame(paired_rows),
        "metrics_at_threshold": metrics_at_chosen_threshold(predictions),
        "cost_sensitivity": attempt(cost_sensitivity_table, predictions),
        "calibration_validation": attempt(calibration_validation_table, predictions, clean, chosen),
        "failure_cases": attempt(failure_cases, predictions, clean, features, chosen, threshold),
        **{
            f"slices_by_{key}": attempt(slice_metrics, predictions, clean, key, chosen, "test", threshold)
            for key in SLICE_KEYS
        },
    }
    for name, table in tables.items():
        if table is not None:
            table.to_csv(out / f"{name}.csv", index=False)

    metadata_path = ws.artifacts / "features_metadata.json"
    (out / "evaluation_manifest.json").write_text(json.dumps({
        "prediction_sha256": hashlib.sha256(ws.predictions_path.read_bytes()).hexdigest(),
        "feature_sha256": hashlib.sha256(ws.features_path.read_bytes()).hexdigest(),
        "feature_metadata": json.loads(metadata_path.read_text()) if metadata_path.exists() else {},
        "chosen_model": chosen, "threshold": threshold, "seed": SEED,
        "day_bootstrap_resamples": 200,
        "fixed_test_period_previously_viewed": True,
        "calibration_diagnostic": "first four May dates fit; last four evaluate and choose thresholds",
        "sigmoid_definition": "regularized logistic regression on clipped probability logit; distinct from model CV sigmoid calibration",
    }, ensure_ascii=False, indent=2) + "\n")

    columns = ["model", "split", "n", "base_rate", "pr_auc", "roc_auc", "accuracy", "brier"]
    print(metrics[columns].to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(f"evaluate: 验证期最优模型 {chosen}，阈值 {threshold:.2f}")
