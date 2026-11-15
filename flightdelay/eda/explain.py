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


# 特征按"信息来源"分组：同一架飞机的来程信息、出发机场近况、计划规模、计划时刻、航线本身。
# 组内特征高度相关，置换重要性会在它们之间分摊，单看一个特征会低估整组的作用。
_FEATURE_GROUPS = {
    "inbound_delay": "inbound_aircraft",
    "inbound_sched_gap": "inbound_aircraft",
    "inbound_state": "inbound_aircraft",
    "leg_of_day": "inbound_aircraft",
    "tail_flights_that_day": "inbound_aircraft",
    "origin_overdue_departures": "airport_status",
    "origin_recent_late_share": "airport_status",
    "origin_recent_departures": "airport_status",
    "origin_recent_dep_delay": "airport_status",
    "origin_hour_flights": "planned_scale",
    "dest_hour_flights": "planned_scale",
    "origin_share": "planned_scale",
    "dest_share": "planned_scale",
    "carrier_share": "planned_scale",
    "dep_minute_of_day": "schedule_time",
    "dep_hour": "schedule_time",
    "day_of_week": "schedule_time",
    "is_weekend": "schedule_time",
    "distance": "route",
    "crs_elapsed_time": "route",
}


def feature_group(feature: str) -> str:
    """特征所属的信息组；未登记的特征归入 other，方便特征表变化时仍能出结果。"""
    return _FEATURE_GROUPS.get(feature, "other")


def group_importance(table: pd.DataFrame) -> pd.DataFrame:
    """把 permutation_table 的特征级重要性按信息组合并：group、features、importance_mean、importance_share。

    importance_mean 是组内特征之和；importance_share 是组和占全部正重要性的比例（组和为负时记 0）。
    负的组和表示打乱该组后指标没有变差，按噪声处理，不解释成"负作用"。
    """
    grouped = table.assign(group=table["feature"].map(feature_group))
    agg = grouped.groupby("group", observed=True).agg(
        features=("feature", "size"), importance_mean=("importance_mean", "sum")
    ).reset_index()
    positive = agg["importance_mean"].clip(lower=0.0).sum()
    agg["importance_share"] = agg["importance_mean"].clip(lower=0.0) / positive if positive > 0 else 0.0
    return agg.sort_values("importance_mean", ascending=False).reset_index(drop=True)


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
        if name == "lgbm":
            group_importance(table).to_csv(out / "importance_groups_lgbm.csv", index=False)
        print(f"explain: {name} 最重要的特征是 {table.loc[0, 'feature']}")
