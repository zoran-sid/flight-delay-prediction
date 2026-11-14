"""延误规律：按某个维度统计航班数和延误率。维护：GSB。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..evaluation.split import assign_split
from ..plotting import COLORS, new_figure, save_figure
from ..schema import TARGET


def with_dep_hour(clean: pd.DataFrame) -> pd.DataFrame:
    """加一列计划起飞小时 dep_hour（0–23），不修改传入的表。"""
    return clean.assign(dep_hour=clean["crs_dep_time"] // 100 % 24)


def delay_rate_by(clean: pd.DataFrame, key: str) -> pd.DataFrame:
    """每个 key 取值的航班数 flights、延误航班数 delayed 和延误率 delay_rate，按 key 排序。"""
    grouped = clean.groupby(key, observed=True)[TARGET]
    table = grouped.agg(flights="size", delayed="sum").reset_index()
    table["delay_rate"] = table["delayed"] / table["flights"]
    return table.sort_values(key).reset_index(drop=True)


def add_interval(table: pd.DataFrame, z: float = 1.96) -> pd.DataFrame:
    """给 delay_rate_by 的结果加两列 ci_low、ci_high：延误率的 Wilson 置信区间（默认 95%）。

    航班少的分组区间宽，提醒读者不要对小样本的高低下结论。不修改传入的表。
    以 p = delayed / flights、n = flights 计：
    中心 = (p + z²/2n) / (1 + z²/n)，半宽 = z·sqrt(p(1−p)/n + z²/4n²) / (1 + z²/n)。
    """
    p = table["delayed"] / table["flights"]
    n = table["flights"].astype(float)
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return table.assign(
        ci_low=(center - half).clip(lower=0.0),
        ci_high=(center + half).clip(upper=1.0),
    )


def daily_delay_rate(clean: pd.DataFrame) -> pd.DataFrame:
    """每天一行，按日期排序：flight_date、flights、delayed、delay_rate，
    以及 split（该日属于 train / valid / test，用 evaluation.split.assign_split 得到）。
    用来找异常日，并比较训练期和测试期的延误水平。
    """
    grouped = clean.groupby("flight_date", observed=True)[TARGET]
    table = grouped.agg(flights="size", delayed="sum").reset_index()
    table["delay_rate"] = table["delayed"] / table["flights"]
    table = table.sort_values("flight_date").reset_index(drop=True)
    table["split"] = assign_split(table["flight_date"]).to_numpy()
    return table[["flight_date", "flights", "delayed", "delay_rate", "split"]]


def plot_delay_rate(table: pd.DataFrame, key: str, path: Path, title: str | None = None) -> Path:
    """延误率柱状图，虚线为总体延误率。"""
    fig, ax = new_figure()
    ax.bar(table[key].astype(str), table["delay_rate"], color=COLORS["primary"])
    overall = table["delayed"].sum() / table["flights"].sum()
    ax.axhline(overall, color=COLORS["muted"], linestyle="--", label=f"overall {overall:.1%}")
    ax.set_xlabel(key)
    ax.set_ylabel("share of flights delayed 15+ min")
    ax.set_title(title or f"Arrival delay rate by {key}")
    ax.legend(frameon=False)
    return save_figure(fig, path)
