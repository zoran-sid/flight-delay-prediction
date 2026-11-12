"""evaluate 阶段入口：读预测表，写指标表、置信区间、阈值结果、分片表现和模型对比图。维护：ZC。"""

from __future__ import annotations

import pandas as pd

from ..config import Workspace
from ..plotting import COLORS, new_figure, save_figure
from ..schema import validate_predictions
from ..todo import attempt
from .errors import slice_metrics
from .metrics import score, score_predictions
from .threshold import choose_threshold
from .uncertainty import bootstrap_table

SLICE_KEYS = ("carrier", "origin")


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


def run(ws: Workspace) -> None:
    predictions = validate_predictions(pd.read_parquet(ws.predictions_path))
    metrics = score_predictions(predictions)
    metrics.to_csv(ws.metrics_path, index=False)
    out = ws.report_dir("zc")
    metrics.to_csv(out / "metrics.csv", index=False)
    plot_pr_auc(metrics, out / "pr_auc_by_model.png")

    clean = pd.read_parquet(ws.clean_path)
    chosen = best_model(metrics)
    tables = {
        "metrics_ci": attempt(bootstrap_table, predictions),
        "metrics_at_threshold": metrics_at_chosen_threshold(predictions),
        **{f"slices_by_{key}": attempt(slice_metrics, predictions, clean, key, chosen) for key in SLICE_KEYS},
    }
    for name, table in tables.items():
        if table is not None:
            table.to_csv(out / f"{name}.csv", index=False)

    columns = ["model", "split", "n", "base_rate", "pr_auc", "roc_auc", "brier"]
    print(metrics[columns].to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(f"evaluate: 验证期最优模型 {chosen}")
