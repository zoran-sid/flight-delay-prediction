"""clean 阶段入口：读取原始数据，写出清洗表和质量表。维护：YHT。"""

from __future__ import annotations

from ..config import Workspace
from ..plotting import COLORS, new_figure, save_figure
from ..schema import validate_clean
from ..todo import attempt
from .audit import clock_audit, cohort_audit
from .clean import ANOMALY_RULES, anomaly_flags, clean_flights
from .load import load_raw
from .quality import (
    daily_coverage,
    label_check,
    label_reference_audit,
    missing_summary,
    monthly_summary,
    status_summary,
)

QUALITY_TABLES = {
    "missing_summary": missing_summary,
    "status_summary": status_summary,
    "daily_coverage": daily_coverage,
    "label_check": label_check,
    "label_reference_audit": label_reference_audit,
    "monthly_summary": monthly_summary,  # 选做：按月看季节差异
}

# 这两张审计表要用到清洗表，所以单独调用（QUALITY_TABLES 里的函数只接收原始表）
AUDIT_TABLES = {
    "clock_audit": clock_audit,
    "cohort_audit": cohort_audit,
}


def _plot_monthly(table, path):
    """选做：按月的航班量与延误率，用来看季节差异。图中文字用英文。"""
    fig, ax = new_figure(width=8.6, height=4.0)
    ax.bar(table["month"], table["flights"] / 1000, color=COLORS["primary"], alpha=0.85)
    ax.set_xlabel("Month")
    ax.set_ylabel("Flights (thousand)")
    ax.tick_params(axis="x", rotation=45)

    twin = ax.twinx()
    twin.plot(
        table["month"],
        table["delay_rate"] * 100,
        color=COLORS["accent"],
        marker="o",
        linewidth=1.8,
        label="Arrival delay rate",
    )
    twin.set_ylabel("Arrival delay rate (%)")
    twin.set_ylim(0, max(35.0, float(table["delay_rate"].max() * 100) + 8))
    twin.grid(False)
    ax.set_title("Flights and arrival delay rate by month")
    return save_figure(fig, path)


def run(ws: Workspace) -> None:
    raw = load_raw(ws)
    clean = validate_clean(clean_flights(raw))
    ws.clean_path.parent.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(ws.clean_path, index=False)

    out = ws.report_dir("yht")
    tables = {}
    for name, build in QUALITY_TABLES.items():
        table = attempt(build, raw)
        if table is not None:
            # 统一用 LF 换行，与 .gitattributes 的 eol=lf 一致，Windows 上重跑不会产生整文件的行尾改动
            table.to_csv(out / f"{name}.csv", index=False, lineterminator="\n")
            tables[name] = table
    flags = attempt(anomaly_flags, raw)
    if flags is not None:
        log = flags[ANOMALY_RULES].sum().rename_axis("rule").reset_index(name="rows")
        log.to_csv(out / "cleaning_log.csv", index=False, lineterminator="\n")
    for name, build in AUDIT_TABLES.items():
        table = attempt(build, raw, clean)
        if table is not None:
            table.to_csv(out / f"{name}.csv", index=False, lineterminator="\n")
            tables[name] = table
    if "monthly_summary" in tables:
        _plot_monthly(tables["monthly_summary"], out / "monthly_overview.png")
    print(f"clean: 原始 {len(raw):,} 行 → 清洗表 {len(clean):,} 行，延误率 {clean['is_delayed'].mean():.1%}")
