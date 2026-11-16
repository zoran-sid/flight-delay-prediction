"""第二轮 LSY 实验：有限模型搜索、时间回溯与校准诊断。

入口：
    python -m flightdelay.models.round2 --sample
    python -m flightdelay.models.round2

实验只使用训练期、验证期和两个预先约定的历史回溯窗口；六月测试期
不会参与候选评分、选择或校准。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from typing import Callable

import joblib
import numpy as np
import pandas as pd

from ..config import SEED, VALID_END, Workspace
from ..evaluation.metrics import score
from ..evaluation.split import assign_split
from ..pipeline import run_stage
from ..schema import TARGET, feature_columns, validate_features
from .calibrate import calibrate
from .registry import LGBM_PARAMS, make_lgbm

FEATURE_VERSION = "provided-frame:unversioned"
SELECTION_MARGIN = 0.003
TRAINING_THREADS = 8

# Four new combinations are fixed before the real-data run. The current LGBM
# configuration is evaluated separately as the same-condition baseline.
CANDIDATES = (
    ("lgbm_leaf63", {"num_leaves": 63, "learning_rate": 0.05, "n_estimators": 400}),
    ("lgbm_leaf127_slow", {"num_leaves": 127, "learning_rate": 0.03, "n_estimators": 600}),
    ("lgbm_leaf255", {"num_leaves": 255, "learning_rate": 0.05, "n_estimators": 300}),
    ("lgbm_leaf127_long", {"num_leaves": 127, "learning_rate": 0.025, "n_estimators": 800}),
)

VALIDATION_COLUMNS = [
    "candidate",
    "status",
    "params",
    "feature_version",
    "train_start",
    "train_end",
    "valid_start",
    "valid_end",
    "n_train",
    "n_valid",
    "pr_auc",
    "roc_auc",
    "brier",
    "fit_seconds",
    "seed",
    "selection_margin",
    "selection_reason",
]

BACKTEST_COLUMNS = [
    "candidate",
    "baseline",
    "window",
    "status",
    "params",
    "feature_version",
    "train_end",
    "valid_start",
    "valid_end",
    "n_train",
    "n_valid",
    "pr_auc",
    "roc_auc",
    "brier",
    "fit_seconds",
    "seed",
    "selection_reason",
]

CALIBRATION_COLUMNS = [
    "model",
    "method",
    "fit_dates",
    "evaluation_dates",
    "n_fit",
    "n_eval",
    "pr_auc",
    "roc_auc",
    "brier",
    "fit_seconds",
    "seed",
]


def _feature_frame(features: pd.DataFrame) -> pd.DataFrame:
    """Exclude the fixed reporting period before validating any feature/label values."""
    dates = pd.to_datetime(features["flight_date"])
    return validate_features(features.loc[dates <= pd.Timestamp(VALID_END)].copy())


def _metric_row(y_true, y_prob) -> dict:
    metrics = score(y_true, y_prob)
    return {key: metrics[key] for key in ("n", "pr_auc", "roc_auc", "brier")}


def _date_range(rows: pd.DataFrame) -> tuple[str, str]:
    dates = pd.to_datetime(rows["flight_date"])
    return dates.min().date().isoformat(), dates.max().date().isoformat()


def _evaluate(
    features: pd.DataFrame,
    name: str,
    make_model_fn: Callable,
    params: dict,
    train_mask: pd.Series,
    valid_mask: pd.Series,
    *,
    selection_reason: str = "",
) -> tuple[dict, object]:
    columns = feature_columns(features)
    train, valid = features.loc[train_mask], features.loc[valid_mask]
    if train.empty or valid.empty:
        raise ValueError(f"{name} 的训练期或验证期为空")
    effective_params = {**params, "n_jobs": TRAINING_THREADS}
    model = make_model_fn(**effective_params)
    started = time.perf_counter()
    model.fit(train[columns], train[TARGET])
    fit_seconds = time.perf_counter() - started
    metrics = _metric_row(valid[TARGET], model.predict_proba(valid[columns])[:, 1])
    train_start, train_end = _date_range(train)
    valid_start, valid_end = _date_range(valid)
    row = {
        "candidate": name,
        "status": "evaluated",
        "params": json.dumps(effective_params, sort_keys=True),
        "feature_version": features.attrs.get("feature_version", FEATURE_VERSION),
        "train_start": train_start,
        "train_end": train_end,
        "valid_start": valid_start,
        "valid_end": valid_end,
        "n_train": len(train),
        "n_valid": len(valid),
        "pr_auc": metrics["pr_auc"],
        "roc_auc": metrics["roc_auc"],
        "brier": metrics["brier"],
        "fit_seconds": fit_seconds,
        "seed": SEED,
        "selection_margin": SELECTION_MARGIN,
        "selection_reason": selection_reason,
    }
    return row, model


def candidate_validation(
    features: pd.DataFrame,
    candidates: tuple[tuple[str, dict], ...] = CANDIDATES,
) -> tuple[pd.DataFrame, dict[str, object]]:
    """Evaluate the fixed baseline and at most four pre-registered candidates."""
    features = _feature_frame(features)
    split = assign_split(features["flight_date"])
    train_mask = split == "train"
    valid_mask = split == "valid"
    rows = []
    fitted = {}

    baseline_row, baseline = _evaluate(
        features,
        "lgbm_baseline",
        make_lgbm,
        dict(LGBM_PARAMS),
        train_mask,
        valid_mask,
        selection_reason="same-condition baseline",
    )
    rows.append(baseline_row)
    fitted["lgbm_baseline"] = baseline

    for name, params in candidates[:4]:
        row, model = _evaluate(features, name, make_lgbm, dict(params), train_mask, valid_mask)
        rows.append(row)
        fitted[name] = model

    table = pd.DataFrame(rows, columns=VALIDATION_COLUMNS)
    baseline_pr = float(table.loc[table["candidate"] == "lgbm_baseline", "pr_auc"].iloc[0])
    meets_margin = (table["candidate"] != "lgbm_baseline") & (
        table["pr_auc"] >= baseline_pr + SELECTION_MARGIN
    )
    table.loc[table["candidate"] != "lgbm_baseline", "status"] = "stopped_no_validation_gain"
    table.loc[table["candidate"] != "lgbm_baseline", "selection_reason"] = (
        f"May PR-AUC did not reach baseline + {SELECTION_MARGIN:.3f}"
    )
    qualified = table.loc[meets_margin]
    if not qualified.empty:
        winner = qualified["pr_auc"].idxmax()
        table.loc[winner, "status"] = "eligible_for_backtest"
        table.loc[winner, "selection_reason"] = (
            f"highest May PR-AUC among candidates reaching baseline + {SELECTION_MARGIN:.3f}"
        )
        excluded = meets_margin & (table.index != winner)
        table.loc[excluded, "selection_reason"] = (
            "reached margin but excluded because at most one candidate may enter backtest"
        )
    return table.sort_values("pr_auc", ascending=False, ignore_index=True), fitted


def temporal_backtest(
    features: pd.DataFrame,
    validation: pd.DataFrame,
    candidates: tuple[tuple[str, dict], ...] = CANDIDATES,
) -> pd.DataFrame:
    """Fairly compare eligible candidates with a refit baseline in two past windows."""
    features = _feature_frame(features)
    eligible = set(
        validation.loc[validation["status"] == "eligible_for_backtest", "candidate"]
    )
    candidate_params = dict(candidates)
    windows = (
        ("train_to_2025_02", "2025-02-28", "2025-03-01", "2025-03-31"),
        ("train_to_2025_03", "2025-03-31", "2025-04-01", "2025-04-30"),
    )
    rows = []
    for window, train_end, valid_start, valid_end in windows:
        dates = pd.to_datetime(features["flight_date"])
        train_mask = dates <= pd.Timestamp(train_end)
        valid_mask = (dates >= pd.Timestamp(valid_start)) & (dates <= pd.Timestamp(valid_end))
        if not eligible:
            rows.append(
                {
                    "candidate": "",
                    "baseline": "lgbm_baseline",
                    "window": window,
                    "status": "not_run_no_eligible_candidate",
                    "params": "",
                    "feature_version": features.attrs.get("feature_version", FEATURE_VERSION),
                    "train_end": train_end,
                    "valid_start": valid_start,
                    "valid_end": valid_end,
                    "n_train": int(train_mask.sum()),
                    "n_valid": int(valid_mask.sum()),
                    "pr_auc": np.nan,
                    "roc_auc": np.nan,
                    "brier": np.nan,
                    "fit_seconds": np.nan,
                    "seed": SEED,
                    "selection_reason": "No May candidate met the pre-registered margin.",
                }
            )
            continue
        models = [("lgbm_baseline", dict(LGBM_PARAMS))]
        models.extend((name, candidate_params[name]) for name in sorted(eligible))
        baseline_pr = None
        for name, params in models:
            row, _ = _evaluate(
                features,
                name,
                make_lgbm,
                params,
                train_mask,
                valid_mask,
            )
            row.update(
                {
                    "baseline": "lgbm_baseline",
                    "window": window,
                    "status": "evaluated",
                }
            )
            row["selection_reason"] = "refit on the same historical window"
            if name == "lgbm_baseline":
                baseline_pr = row["pr_auc"]
            rows.append({key: row.get(key) for key in BACKTEST_COLUMNS})
        for row in rows[-len(models) :]:
            if row["candidate"] != "lgbm_baseline":
                row["selection_reason"] = (
                    f"candidate_minus_baseline_pr_auc={row['pr_auc'] - baseline_pr:.6f}"
                )
    return pd.DataFrame(rows, columns=BACKTEST_COLUMNS)


def calibration_validation(features: pd.DataFrame) -> pd.DataFrame:
    """Fit calibration on the first half of May and evaluate on the second half."""
    features = _feature_frame(features)
    split = assign_split(features["flight_date"])
    train = features.loc[split == "train"]
    valid = features.loc[split == "valid"]
    dates = sorted(pd.to_datetime(valid["flight_date"]).dt.normalize().unique())
    if len(dates) < 2:
        raise ValueError("校准诊断至少需要两个验证日期")
    midpoint = len(dates) // 2
    fit_dates, eval_dates = dates[:midpoint], dates[midpoint:]
    fit_mask = pd.to_datetime(valid["flight_date"]).dt.normalize().isin(fit_dates)
    eval_mask = pd.to_datetime(valid["flight_date"]).dt.normalize().isin(eval_dates)
    columns = feature_columns(features)
    base = make_lgbm(**LGBM_PARAMS, n_jobs=TRAINING_THREADS)
    base.fit(train[columns], train[TARGET])
    x_fit, y_fit = valid.loc[fit_mask, columns], valid.loc[fit_mask, TARGET]
    x_eval, y_eval = valid.loc[eval_mask, columns], valid.loc[eval_mask, TARGET]
    rows = []
    for method in ("raw", "isotonic", "sigmoid"):
        started = time.perf_counter()
        model = base if method == "raw" else calibrate(base, x_fit, y_fit, method)
        probabilities = model.predict_proba(x_eval)[:, 1]
        metrics = _metric_row(y_eval, probabilities)
        rows.append(
            {
                "model": "lgbm",
                "method": method,
                "fit_dates": ",".join(pd.Timestamp(value).date().isoformat() for value in fit_dates),
                "evaluation_dates": ",".join(
                    pd.Timestamp(value).date().isoformat() for value in eval_dates
                ),
                "n_fit": len(x_fit),
                "n_eval": len(x_eval),
                "pr_auc": metrics["pr_auc"],
                "roc_auc": metrics["roc_auc"],
                "brier": metrics["brier"],
                "fit_seconds": time.perf_counter() - started,
                "seed": SEED,
            }
        )
    return pd.DataFrame(rows, columns=CALIBRATION_COLUMNS)


def run_experiment(ws: Workspace) -> dict[str, pd.DataFrame]:
    """Run the independent second-round experiment and write its three tables."""
    started = time.perf_counter()
    if not ws.features_path.exists():
        run_stage("features", ws)
    features = _feature_frame(pd.read_parquet(ws.features_path))
    metadata_path = ws.artifacts / "features_metadata.json"
    metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    feature_hash = hashlib.sha256(ws.features_path.read_bytes()).hexdigest()
    features.attrs["feature_version"] = f"{metadata.get('version', 'unversioned')}:sha256:{feature_hash}"
    validation, fitted = candidate_validation(features)
    backtest = temporal_backtest(features, validation)
    calibration = calibration_validation(features)
    out = ws.report_dir("lsy")
    validation.to_csv(out / "candidate_validation.csv", index=False, lineterminator="\n")
    backtest.to_csv(out / "temporal_backtest.csv", index=False, lineterminator="\n")
    calibration.to_csv(out / "calibration_validation.csv", index=False, lineterminator="\n")
    (out / "round2_manifest.json").write_text(json.dumps({
        "feature_version": features.attrs["feature_version"],
        "features_metadata": metadata,
        "validation_end": VALID_END,
        "registered_candidates": CANDIDATES,
        "selection_margin": SELECTION_MARGIN,
        "training_threads": TRAINING_THREADS,
        "elapsed_seconds": time.perf_counter() - started,
        "new_candidate_count": min(len(CANDIDATES), 4),
        "test_period_used_for_selection": False,
    }, ensure_ascii=False, indent=2) + "\n")
    model_dir = ws.artifacts / "round2_models"
    model_dir.mkdir(parents=True, exist_ok=True)
    for name, model in fitted.items():
        joblib.dump(model, model_dir / f"{name}.joblib")
    return {
        "candidate_validation": validation,
        "temporal_backtest": backtest,
        "calibration_validation": calibration,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LSY round-two model experiments.")
    parser.add_argument("--sample", action="store_true", help="use synthetic sample data")
    args = parser.parse_args()
    tables = run_experiment(Workspace("sample" if args.sample else "real"))
    for name, table in tables.items():
        print(f"{name}: {len(table)} rows")
        if "status" in table:
            print(table[["candidate", "status"]].to_string(index=False))


if __name__ == "__main__":
    main()
