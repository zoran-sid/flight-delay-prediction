"""Four predeclared feature sets; fixed rows, model parameters and random seed."""

from __future__ import annotations

import json
import time

import pandas as pd

from ..config import LEAD_MINUTES, SEED, Workspace
from ..evaluation.metrics import score
from ..evaluation.split import assign_split
from ..models.registry import LGBM_PARAMS, make_lgbm
from ..schema import TARGET, feature_columns, validate_features
from .catalog import CATALOG

ABLATIONS = (
    ("schedule", ("time", "schedule")),
    ("schedule_congestion", ("time", "schedule", "congestion")),
    ("schedule_congestion_inbound", ("time", "schedule", "congestion", "inbound")),
    ("full", ("time", "schedule", "congestion", "inbound", "status")),
)


def ablation_table(features: pd.DataFrame, make_model=make_lgbm, include_test: bool = False) -> pd.DataFrame:
    """Default is validation-only; opt-in fixed test reporting fits the same four models.

    Test rows are removed before feature validation/training in validation-only mode.
    No parameters, rows, sets or thresholds are selected by this function.
    """
    split = assign_split(features["flight_date"])
    if not include_test:
        features = features.loc[split != "test"].copy()
    features = validate_features(features)
    split = assign_split(features["flight_date"])
    train = features.loc[split == "train"]
    if train.empty or not (split == "valid").any():
        raise ValueError("ablation needs training and validation flights")
    rows = []
    for label, groups in ABLATIONS:
        columns = [c for c in feature_columns(features) if CATALOG[c][0] in groups]
        model = make_model()
        started = time.perf_counter()
        model.fit(train[columns], train[TARGET])
        elapsed = time.perf_counter() - started
        for period in (("valid", "test") if include_test else ("valid",)):
            held = features.loc[split == period]
            if held.empty:
                continue
            result = score(held[TARGET], model.predict_proba(held[columns])[:, 1])
            rows.append({"feature_set": label, "split": period, "n_features": len(columns),
                         "fit_seconds": elapsed, "seed": SEED, "lead_minutes": LEAD_MINUTES, **result})
    return pd.DataFrame(rows)


def run(ws: Workspace) -> None:
    """Prespecified fixed-report run; freeze record is reports/zc/experiment_plan.md."""
    started = time.perf_counter()
    features = pd.read_parquet(ws.features_path)
    threads = 1 if ws.is_sample else 8
    table = ablation_table(features, make_model=lambda: make_lgbm(n_jobs=threads), include_test=True)
    out = ws.report_dir("zc")
    table.to_csv(out / "ablation.csv", index=False)
    manifest = {"model": "LightGBM", "params": LGBM_PARAMS, "n_jobs": threads, "seed": SEED, "lead_minutes": LEAD_MINUTES,
                "feature_sets": {label: groups for label, groups in ABLATIONS},
                "elapsed_seconds": time.perf_counter() - started,
                "selection": "none; all predeclared comparisons retained; fixed previously viewed June report"}
    (out / "ablation_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(table[["feature_set", "split", "n_features", "pr_auc", "roc_auc", "brier", "fit_seconds"]].to_string(index=False))
