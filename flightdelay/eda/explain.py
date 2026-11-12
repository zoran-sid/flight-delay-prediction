"""模型解释：置换重要性。维护：GSB。

打乱某个特征后模型在验证集上的 PR-AUC 下降多少，下降越多说明模型越依赖它。
重要性反映的是模型的依赖，不代表该因素导致延误。
"""

from __future__ import annotations

import pandas as pd
from sklearn.inspection import permutation_importance

from ..config import SEED, Workspace
from ..evaluation.split import assign_split
from ..models.store import list_models, load_model
from ..schema import TARGET, feature_columns, validate_features


def permutation_table(
    model, X: pd.DataFrame, y: pd.Series, n_repeats: int = 3, max_rows: int = 20000, seed: int = SEED
) -> pd.DataFrame:
    """每个特征的 importance_mean / importance_std，重要的在前。行数超过 max_rows 时抽样。"""
    if len(X) > max_rows:
        X = X.sample(max_rows, random_state=seed)
        y = y.loc[X.index]
    result = permutation_importance(
        model, X, y, scoring="average_precision", n_repeats=n_repeats, random_state=seed
    )
    table = pd.DataFrame(
        {"feature": X.columns, "importance_mean": result.importances_mean, "importance_std": result.importances_std}
    )
    return table.sort_values("importance_mean", ascending=False).reset_index(drop=True)


def run(ws: Workspace) -> None:
    """explain 阶段入口：对每个已保存的模型（基线 prior 除外）在验证集上计算置换重要性。"""
    features = validate_features(pd.read_parquet(ws.features_path))
    valid = features[assign_split(features["flight_date"]) == "valid"]
    X, y = valid[feature_columns(features)], valid[TARGET]
    out = ws.report_dir("gsb")
    for name in list_models(ws):
        if name == "prior":
            continue
        table = permutation_table(load_model(ws, name), X, y)
        table.to_csv(out / f"importance_{name}.csv", index=False)
        print(f"explain: {name} 最重要的特征是 {table.loc[0, 'feature']}")
