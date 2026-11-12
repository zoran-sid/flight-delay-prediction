"""候选变量与是否延误的关联强度，为选特征提供依据。维护：GSB。

关联不等于因果：某航司延误率高，可能只是因为它的航班集中在繁忙机场和晚间时段。
"""

from __future__ import annotations

import pandas as pd

from ..schema import TARGET  # noqa: F401  （实现 association_table 时会用到）
from ..todo import pending


def cramers_v(x: pd.Series, y: pd.Series) -> float:
    """两个分类变量的 Cramér's V，范围 0–1，0 表示无关联。

    V = sqrt(χ² / (n · (min(行数, 列数) − 1)))，χ² 来自 x 与 y 的列联表，**不做连续性修正**
    （scipy.stats.chi2_contingency 要传 correction=False）。任一变量只有一个取值时返回 0.0。
    """
    pending("GSB", "cramers_v 关联强度")


def association_table(clean: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """每个候选列与标签 is_delayed 的 Cramér's V，强的在前。

    列：column、levels（该列不同取值的个数）、cramers_v。
    """
    pending("GSB", "association_table 关联强度排序表")
