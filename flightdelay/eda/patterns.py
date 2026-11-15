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


SPLIT_ORDER = ("train", "valid", "test")


def split_summary(table: pd.DataFrame) -> pd.DataFrame:
    """把 daily_delay_rate 的结果按 train / valid / test 汇总，用于在图上标注。

    列：split、start、end、days、flights、delayed、delay_rate。只保留实际出现的期；
    延误率按该期全部航班重算（不是每日延误率的简单平均）。不修改传入的表。
    """
    rows = []
    for split in SPLIT_ORDER:
        part = table[table["split"] == split]
        if part.empty:
            continue
        rows.append(
            {
                "split": split,
                "start": part["flight_date"].min(),
                "end": part["flight_date"].max(),
                "days": int(len(part)),
                "flights": int(part["flights"].sum()),
                "delayed": int(part["delayed"].sum()),
                "delay_rate": part["delayed"].sum() / part["flights"].sum(),
            }
        )
    return pd.DataFrame(rows, columns=["split", "start", "end", "days", "flights", "delayed", "delay_rate"])


def plot_daily_delay_rate(table: pd.DataFrame, path: Path, title: str | None = None) -> Path:
    """每日延误率折线图，标注训练/验证/测试的边界，并在角落列出每期天数、样本量和延误率。

    数字全部取自传入的 daily_delay_rate 表（与 reports/ 下同名 CSV 一致），图上不另算。
    """
    fig, ax = new_figure(9.0, 4.2)
    dates = pd.to_datetime(table["flight_date"])
    ax.plot(dates, table["delay_rate"], color=COLORS["primary"], linewidth=1.1, marker="o", markersize=2.5,
            label="daily delay rate")
    summary = split_summary(table)
    for row in summary.itertuples():
        ax.axvspan(row.start, row.end, color=COLORS["muted"], alpha=0.06, linewidth=0)
        if row.split != SPLIT_ORDER[0]:
            ax.axvline(row.start, color=COLORS["accent"], linestyle="--", linewidth=1.0)
            ax.text(row.start, 0.015, f" {row.split}", transform=ax.get_xaxis_transform(),
                    rotation=90, ha="left", va="bottom", fontsize=9, color=COLORS["accent"])
    overall = table["delayed"].sum() / table["flights"].sum()
    ax.axhline(overall, color=COLORS["muted"], linestyle=":", linewidth=1.0, label=f"overall {overall:.1%}")
    labels = "\n".join(
        f"{row.split}: {row.days} days, {row.flights:,} flights, {row.delay_rate:.1%}" for row in summary.itertuples()
    )
    ax.text(0.012, 0.97, labels, transform=ax.transAxes, ha="left", va="top", fontsize=8.5,
            bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": COLORS["muted"], "alpha": 0.85})
    ax.set_xlabel("flight date")
    ax.set_ylabel("share of flights delayed 15+ min")
    ax.set_title(title or "Daily arrival-delay rate with train / valid / test boundaries")
    ax.legend(frameon=False, loc="upper right")
    return save_figure(fig, path)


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
