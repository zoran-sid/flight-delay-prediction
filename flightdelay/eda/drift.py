"""训练期和测试期的分布是否不同（分布漂移）。维护：GSB。"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..evaluation.split import assign_split


def psi(expected: pd.Series, actual: pd.Series, floor: float = 1e-4) -> float:
    """两组分类取值的 PSI（population stability index），越大表示分布差别越大。

    先算每个取值在两组中的占比 e、a（取值范围为两组的并集，占比小于 floor 的按 floor 计），
    PSI = Σ (a − e) · ln(a / e)。两组分布相同时为 0。常用经验线：0.1 以下稳定，0.25 以上明显变化。
    """
    e_share = expected.value_counts(normalize=True)
    a_share = actual.value_counts(normalize=True)
    if e_share.empty or a_share.empty:
        return 0.0
    index = e_share.index.union(a_share.index)
    e = e_share.reindex(index, fill_value=0.0).clip(lower=floor)
    a = a_share.reindex(index, fill_value=0.0).clip(lower=floor)
    return float(((a - e) * np.log(a / e)).sum())


def period_shift(clean: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """比较训练期（expected）和测试期（actual）：每个候选列一行，列为 column、psi，差别大的在前。

    切分用 evaluation.split.assign_split(clean["flight_date"])。
    """
    split = assign_split(clean["flight_date"])
    train = clean.loc[split.to_numpy() == "train"]
    test = clean.loc[split.to_numpy() == "test"]
    rows = [{"column": column, "psi": psi(train[column], test[column])} for column in columns]
    return pd.DataFrame(rows, columns=["column", "psi"]).sort_values("psi", ascending=False).reset_index(drop=True)
