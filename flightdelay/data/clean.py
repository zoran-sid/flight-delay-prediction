"""原始表 → 清洗表（契约见 schema.CLEAN_COLUMNS）。维护：YHT。

v0 只做最少的事：改列名、去掉没有标签的航班（取消、改航）、生成标签和计划起飞时刻。
anomaly_flags 实现后，被标记的异常行会自动从清洗表中去掉，并在 reports/yht/cleaning_log.csv 记录行数。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import DELAY_THRESHOLD_MIN
from ..schema import CLEAN_COLUMNS, OUTCOME_COLUMNS, RAW_RENAME, TARGET
from ..todo import attempt, pending

ANOMALY_RULES = ["duplicate", "bad_time", "bad_distance", "bad_duration"]

_INT_COLUMNS = ["day_of_week", "flight_number", "crs_dep_time", "crs_arr_time"]
_FLOAT_COLUMNS = ["crs_elapsed_time", "distance", *OUTCOME_COLUMNS]


def anomaly_flags(raw: pd.DataFrame) -> pd.DataFrame:
    """逐行标记异常。返回与 raw 行数、索引相同的布尔表，列为 ANOMALY_RULES：

    duplicate    FlightDate、Reporting_Airline、Flight_Number_Reporting_Airline、Origin、CRSDepTime
                 都相同的重复行（第一次出现的不算）
    bad_time     CRSDepTime 或 CRSArrTime 缺失，或不是合法的 hhmm（应在 0–2400 之间且分钟不超过 59）
    bad_distance Distance 缺失或不大于 0
    bad_duration CRSElapsedTime 有值但不大于 0
    """
    pending("YHT", "anomaly_flags 异常行标记")


def clean_flights(raw: pd.DataFrame) -> pd.DataFrame:
    """一行一个有到达记录的航班。flight_id 是该航班在原始表中的行号，重跑不变。"""
    df = raw.reset_index(drop=True).rename(columns=RAW_RENAME)
    df.insert(0, "flight_id", np.arange(len(df), dtype="int64"))
    for name in (*_INT_COLUMNS, *_FLOAT_COLUMNS):
        df[name] = pd.to_numeric(df[name], errors="coerce")

    has_label = (
        (df["Cancelled"].fillna(0) == 0)
        & (df["Diverted"].fillna(0) == 0)
        & df["arr_delay"].notna()
        & df[_INT_COLUMNS].notna().all(axis=1)
    )
    flags = attempt(anomaly_flags, raw)
    if flags is not None:
        has_label &= ~flags[ANOMALY_RULES].any(axis=1).to_numpy()
    df = df.loc[has_label].copy()

    df[_INT_COLUMNS] = df[_INT_COLUMNS].astype("int64")
    df[_FLOAT_COLUMNS] = df[_FLOAT_COLUMNS].astype("float64")
    df["flight_date"] = pd.to_datetime(df["flight_date"])
    minutes = (df["crs_dep_time"] // 100 % 24) * 60 + df["crs_dep_time"] % 100
    df["crs_dep_ts"] = df["flight_date"] + pd.to_timedelta(minutes, unit="m")
    df[TARGET] = (df["arr_delay"] >= DELAY_THRESHOLD_MIN).astype("int64")
    return df[list(CLEAN_COLUMNS)].reset_index(drop=True)
