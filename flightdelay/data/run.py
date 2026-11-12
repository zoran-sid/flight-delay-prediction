"""clean 阶段入口：读取原始数据，写出清洗表和质量表。维护：YHT。"""

from __future__ import annotations

from ..config import Workspace
from ..schema import validate_clean
from ..todo import attempt
from .clean import ANOMALY_RULES, anomaly_flags, clean_flights
from .load import load_raw
from .quality import daily_coverage, label_check, missing_summary, status_summary

QUALITY_TABLES = {
    "missing_summary": missing_summary,
    "status_summary": status_summary,
    "daily_coverage": daily_coverage,
    "label_check": label_check,
}


def run(ws: Workspace) -> None:
    raw = load_raw(ws)
    clean = validate_clean(clean_flights(raw))
    ws.clean_path.parent.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(ws.clean_path, index=False)

    out = ws.report_dir("yht")
    for name, build in QUALITY_TABLES.items():
        table = attempt(build, raw)
        if table is not None:
            table.to_csv(out / f"{name}.csv", index=False)
    flags = attempt(anomaly_flags, raw)
    if flags is not None:
        log = flags[ANOMALY_RULES].sum().rename_axis("rule").reset_index(name="rows")
        log.to_csv(out / "cleaning_log.csv", index=False)
    print(f"clean: 原始 {len(raw):,} 行 → 清洗表 {len(clean):,} 行，延误率 {clean['is_delayed'].mean():.1%}")
