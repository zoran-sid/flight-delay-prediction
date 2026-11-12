"""从 BTS 原始压缩包生成仓库里的数据文件 data/flights.parquet。维护：YHT。

成员平时不需要运行它：数据文件已经在仓库里。只有要核对或重建数据时才运行 `python main.py dataset`
（会下载 12 个压缩包，共约 355 MB，放在 data/raw/，不进仓库）。

抽样方式：从 DATASET_START 起每 SAMPLE_EVERY_DAYS 天取 1 天，保留当天的**全部**航班。
按整天抽而不是按航班抽，是为了让“同机场同小时的航班数”“飞机当天第几段”这类特征仍然准确；
间隔 4 天与一周 7 天互质，所以星期一到星期日出现的次数基本相同。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..config import DATASET_START, MONTHS, SAMPLE_EVERY_DAYS, Workspace
from ..schema import RAW_COLUMNS
from .download import download_month
from .load import read_bts_zip

# 固定的行顺序：flight_id 就是这个顺序下的行号
SORT_COLUMNS = ["FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin", "CRSDepTime"]


def is_sampled_day(flight_date: pd.Series, start: str = DATASET_START, every: int = SAMPLE_EVERY_DAYS) -> pd.Series:
    """日期是否在抽样日上：距 start 的天数能被 every 整除。"""
    days = (pd.to_datetime(flight_date) - pd.Timestamp(start)).dt.days
    return (days >= 0) & (days % every == 0)


def build_dataset(ws: Workspace, months=MONTHS) -> Path:
    """下载各月压缩包，保留抽样日的全部航班和契约中的原始列，写入 ws.dataset_path。"""
    parts = []
    for month in months:
        raw = read_bts_zip(download_month(month, ws.raw_dir))
        kept = raw[is_sampled_day(raw["FlightDate"])]
        print(f"dataset: {month} 共 {len(raw):,} 行，保留 {kept['FlightDate'].nunique()} 天 {len(kept):,} 行")
        parts.append(kept)
    data = pd.concat(parts, ignore_index=True)
    data = data.sort_values(SORT_COLUMNS, kind="stable").reset_index(drop=True)
    ws.dataset_path.parent.mkdir(parents=True, exist_ok=True)
    data[RAW_COLUMNS].to_parquet(ws.dataset_path, index=False, compression="zstd")
    return ws.dataset_path
