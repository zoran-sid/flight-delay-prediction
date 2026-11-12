"""features 阶段入口：读清洗表，写特征表和特征目录。维护：TYX。"""

from __future__ import annotations

import pandas as pd

from ..config import Workspace
from ..schema import feature_columns, validate_clean, validate_features
from .build import build_features
from .catalog import feature_catalog


def run(ws: Workspace) -> None:
    clean = validate_clean(pd.read_parquet(ws.clean_path))
    features = validate_features(build_features(clean))
    features.to_parquet(ws.features_path, index=False)
    feature_catalog(features).to_csv(ws.report_dir("tyx") / "feature_catalog.csv", index=False)
    print(f"features: {len(features):,} 行，{len(feature_columns(features))} 个特征")
