"""调参：只用训练期和验证期，测试期不参与。维护：LSY。"""

from __future__ import annotations

import itertools
import time
from typing import Callable

import pandas as pd
from sklearn.metrics import average_precision_score

from ..config import Workspace
from ..evaluation.split import assign_split
from ..schema import validate_features
from ..todo import pending
from .registry import SEARCH_SPACES


def tune(features: pd.DataFrame, make_model: Callable, grid: dict[str, list]) -> pd.DataFrame:
    """网格搜索。对 grid 中每一种参数组合：make_model(**参数) → 用训练期航班训练 → 在验证期算 PR-AUC。

    返回每种组合一行、valid_pr_auc 高的在前：grid 的每个键各占一列，另有
    valid_pr_auc 和 fit_seconds（训练耗时，秒）。
    切分用 evaluation.split.assign_split；**不能读取测试期的任何一行**（验收测试会检查）。
    """
    features = validate_features(features)
    split = assign_split(features["flight_date"])
    train = features[split == "train"]
    valid = features[split == "valid"]
    columns = [
        column for column in features.columns
        if column not in {"flight_id", "flight_date", "is_delayed"}
    ]
    if train.empty:
        raise ValueError("训练期没有航班，请检查切分日期")
    if valid.empty:
        raise ValueError("验证期没有航班，请检查切分日期")

    keys = list(grid)
    results = []
    for values in itertools.product(*(grid[key] for key in keys)):
        params = dict(zip(keys, values))
        model = make_model(**params)
        started = time.perf_counter()
        model.fit(train[columns], train["is_delayed"])
        fit_seconds = time.perf_counter() - started
        probabilities = model.predict_proba(valid[columns])[:, 1]
        results.append(
            {
                **params,
                "valid_pr_auc": average_precision_score(valid["is_delayed"], probabilities),
                "fit_seconds": fit_seconds,
            }
        )
    return pd.DataFrame(results).sort_values("valid_pr_auc", ascending=False, ignore_index=True)


def run(ws: Workspace) -> None:
    """tune 阶段入口（不包含在 `python main.py all` 中，因为较慢）。"""
    features = validate_features(pd.read_parquet(ws.features_path))
    out = ws.report_dir("lsy")
    for name, (make_model, grid) in SEARCH_SPACES.items():
        table = tune(features, make_model, grid)
        table.to_csv(out / f"tuning_{name}.csv", index=False)
        print(f"tune: {name} 最优 {table.iloc[0].to_dict()}")
