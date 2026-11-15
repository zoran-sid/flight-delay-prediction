"""features 阶段入口：读清洗表，写特征表和特征目录。维护：ZC。"""

from __future__ import annotations

import pandas as pd
import json

from ..config import Workspace
from ..data.load import load_raw
from ..schema import feature_columns, validate_clean, validate_features
from .build import build_features
from .catalog import feature_catalog
from .context import observation_context
from .audit import feature_availability


def run(ws: Workspace) -> None:
    clean = validate_clean(pd.read_parquet(ws.clean_path))
    context = observation_context(load_raw(ws))
    features = validate_features(build_features(clean, context=context))
    features.to_parquet(ws.features_path, index=False)
    (ws.artifacts / "features_metadata.json").write_text(json.dumps({
        "version": "round2_raw_context_v1", "targets": len(clean), "context_schedules": len(context),
        "assumptions": ["published schedules available at T", "final tail assignment assumed known",
                        "same sampled service date only; no missing-day history invented"],
        "legacy_api": "build_features(clean) without context preserves first-round behavior",
    }, ensure_ascii=False, indent=2) + "\n")
    feature_catalog(features).to_csv(ws.report_dir("zc") / "feature_catalog.csv", index=False)
    feature_availability().to_csv(ws.report_dir("zc") / "feature_availability.csv", index=False)
    print(f"features: {len(features):,} 行，{len(feature_columns(features))} 个特征")
