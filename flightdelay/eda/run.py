"""eda 阶段入口：读清洗表，写延误规律的表和图。维护：GSB。"""

from __future__ import annotations

import pandas as pd

from ..config import Workspace
from ..schema import validate_clean
from ..todo import attempt
from .association import association_table
from .drift import period_shift
from .patterns import (
    add_interval,
    daily_delay_rate,
    delay_rate_by,
    plot_daily_delay_rate,
    plot_delay_rate,
    with_dep_hour,
)

PATTERN_KEYS = ("dep_hour", "day_of_week", "carrier")
CANDIDATES = ["dep_hour", "day_of_week", "carrier", "origin", "dest"]


def run(ws: Workspace) -> None:
    clean = with_dep_hour(validate_clean(pd.read_parquet(ws.clean_path)))
    out = ws.report_dir("gsb")
    for key in PATTERN_KEYS:
        table = delay_rate_by(clean, key)
        with_ci = attempt(add_interval, table)
        (table if with_ci is None else with_ci).to_csv(out / f"delay_rate_by_{key}.csv", index=False)
        plot_delay_rate(table, key, out / f"delay_rate_by_{key}.png")
    tables = {
        "daily_delay_rate": attempt(daily_delay_rate, clean),
        "association": attempt(association_table, clean, CANDIDATES),
        "period_shift": attempt(period_shift, clean, CANDIDATES),
    }
    for name, table in tables.items():
        if table is not None:
            table.to_csv(out / f"{name}.csv", index=False)
    daily = tables["daily_delay_rate"]
    if daily is not None:
        plot_daily_delay_rate(daily, out / "daily_delay_rate.png")
    print(f"eda: 图表写入 {out}")
