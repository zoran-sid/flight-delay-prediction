"""train 阶段入口：读特征表，写预测表并保存模型。维护：LSY。"""

from __future__ import annotations

import pandas as pd

from ..config import Workspace
from ..schema import validate_features, validate_predictions
from .store import save_model
from .train import fit_predict


def run(ws: Workspace) -> None:
    features = validate_features(pd.read_parquet(ws.features_path))
    predictions, fitted = fit_predict(features)
    validate_predictions(predictions).to_parquet(ws.predictions_path, index=False)
    for name, model in fitted.items():
        save_model(ws, name, model)
    print(f"train: 训练了 {', '.join(fitted)}，预测表 {len(predictions):,} 行")
