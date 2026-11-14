"""候选变量与是否延误的关联强度，为选特征提供依据。维护：GSB。

关联不等于因果：某航司延误率高，可能只是因为它的航班集中在繁忙机场和晚间时段。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from ..schema import TARGET


def cramers_v(x: pd.Series, y: pd.Series) -> float:
    """两个分类变量的 Cramér's V，范围 0–1，0 表示无关联。

    V = sqrt(χ² / (n · (min(行数, 列数) − 1)))，χ² 来自 x 与 y 的列联表，**不做连续性修正**
    （scipy.stats.chi2_contingency 要传 correction=False）。任一变量只有一个取值时返回 0.0。
    """
    table = pd.crosstab(x, y)
    if min(table.shape) < 2:
        return 0.0
    n = int(table.to_numpy().sum())
    if n <= 1:
        return 0.0
    try:
        chi2 = float(chi2_contingency(table, correction=False)[0])
    except ValueError:  # 例如某行或某列全为 0，理论频数为 0
        return 0.0
    return float(np.sqrt(chi2 / (n * (min(table.shape) - 1))))


def association_table(clean: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """每个候选列与标签 is_delayed 的 Cramér's V，强的在前。

    列：column、levels（该列不同取值的个数）、cramers_v。
    """
    rows = [
        {
            "column": column,
            "levels": int(clean[column].nunique()),
            "cramers_v": cramers_v(clean[column], clean[TARGET]),
        }
        for column in columns
    ]
    return pd.DataFrame(rows, columns=["column", "levels", "cramers_v"]).sort_values(
        "cramers_v", ascending=False
    ).reset_index(drop=True)
