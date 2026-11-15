"""提前量曲线：预测得越早，能用的信息越少，效果越差。维护：ZC。

同一个模型、同一组特征，只改预测时点，从起飞前 6 小时一直到计划起飞时刻；最后再加一行
“起飞之后”（把实际起飞延误也当作输入）作为不同信息条件的参照。

`python main.py leadcurve` 运行（耗时写入 manifest，不包含在 all 中）。
"""

from __future__ import annotations

import pandas as pd
import json
import time

from ..config import LEAD_MINUTES, Workspace
from ..evaluation.metrics import score
from ..evaluation.split import assign_split
from ..models.registry import LGBM_PARAMS, make_lgbm
from ..data.load import load_raw
from ..plotting import COLORS, new_figure, save_figure
from ..schema import TARGET, feature_columns, validate_clean
from .build import build_features
from .context import observation_context

LEADS = (360, 240, 180, 120, 90, 60, 30, 0)
AFTER_TAKEOFF = "after take-off"
CURVE_COLUMNS = ["prediction_time", "lead_minutes", "valid_pr_auc", "test_pr_auc", "test_roc_auc", "test_accuracy"]


def lead_time_curve(clean: pd.DataFrame, leads=LEADS, make_model=make_lgbm, context: pd.DataFrame | None = None) -> pd.DataFrame:
    """每个预测时点一行，列为 CURVE_COLUMNS；最后一行是“起飞之后”，lead_minutes 为缺失。

    每个时点都重新生成特征、重新在训练期训练，在验证期和测试期评价。
    """
    split = assign_split(clean["flight_date"])
    target = clean[TARGET]
    rows, features = [], None

    def evaluate(label, lead, X):
        model = make_model().fit(X[split == "train"], target[split == "train"])
        valid = score(target[split == "valid"], model.predict_proba(X[split == "valid"])[:, 1])
        test = score(target[split == "test"], model.predict_proba(X[split == "test"])[:, 1])
        rows.append([label, lead, valid["pr_auc"], test["pr_auc"], test["roc_auc"], test["accuracy"]])

    for lead in leads:
        features = build_features(clean, lead_minutes=lead, context=context)
        evaluate(f"{lead} min before departure", lead, features[feature_columns(features)])
    if features is None:
        raise ValueError("lead-time curve needs at least one lead")
    if lead != 0:
        features = build_features(clean, lead_minutes=0, context=context)
    known_at_takeoff = features[feature_columns(features)].assign(actual_departure_delay=clean["dep_delay"])
    evaluate(AFTER_TAKEOFF, None, known_at_takeoff)
    return pd.DataFrame(rows, columns=CURVE_COLUMNS)


def plot_lead_time_curve(curve: pd.DataFrame, path) -> None:
    """横轴是提前量（越往右越接近起飞），虚线是“起飞之后”的参照水平。"""
    timed = curve[curve["lead_minutes"].notna()].sort_values("lead_minutes", ascending=False)
    after = curve[curve["lead_minutes"].isna()]
    fig, ax = new_figure()
    for column, color, label in (("test_pr_auc", "primary", "PR-AUC"), ("test_roc_auc", "accent", "ROC-AUC")):
        ax.plot(timed["lead_minutes"], timed[column], marker="o", color=COLORS[color], label=label)
        if not after.empty:
            ax.axhline(float(after[column].iloc[0]), color=COLORS[color], linestyle="--", alpha=0.5)
    ax.axvline(LEAD_MINUTES, color=COLORS["muted"], linestyle=":", label=f"our choice: {LEAD_MINUTES} min")
    ax.invert_xaxis()
    ax.set_xlabel("minutes before scheduled departure")
    ax.set_ylabel("score on the test period")
    ax.set_title("Earlier predictions know less (dashed: after take-off)")
    ax.legend(frameon=False)
    save_figure(fig, path)


def run(ws: Workspace) -> None:
    """leadcurve 阶段入口。"""
    started = time.perf_counter()
    clean = validate_clean(pd.read_parquet(ws.clean_path))
    context = observation_context(load_raw(ws))
    threads = 1 if ws.is_sample else 8
    curve = lead_time_curve(clean, make_model=lambda: make_lgbm(n_jobs=threads), context=context)
    out = ws.report_dir("zc")
    curve.to_csv(out / "lead_time_curve.csv", index=False)
    plot_lead_time_curve(curve, out / "lead_time_curve.png")
    (out / "lead_time_manifest.json").write_text(json.dumps({
        "params": LGBM_PARAMS, "n_jobs": threads, "elapsed_seconds": time.perf_counter() - started,
        "context": "raw schedules; same-day inferred reference clock",
        "leads": LEADS, "selection": "none; 120 minutes fixed before evaluation",
    }, indent=2) + "\n")
    print(curve.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
