"""原始表 → 清洗表（契约见 schema.CLEAN_COLUMNS）。维护：YHT。

v0 做的事：改列名、去掉没有标签的航班（取消、改航）、生成标签，以及把 hhmm 时刻换成完整的时间戳。
时间戳都是“某个机场的当地时钟”：起飞用出发地时钟，到达用到达地时钟。数据里没有时区，
但计划飞行时长不受时区影响，所以 时差 = (计划到达 − 计划起飞) − 计划时长，记在 clock_shift_min 里。
anomaly_flags 标出的异常行不会进入清洗表，每条规则影响多少行记在 reports/yht/cleaning_log.csv 里。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import DELAY_THRESHOLD_MIN
from ..schema import CLEAN_COLUMNS, OUTCOME_COLUMNS, RAW_RENAME, TARGET
from ..todo import attempt

ANOMALY_RULES = ["duplicate", "bad_time", "bad_distance", "bad_duration"]

# 同一架次只应出现一次：日期、航司、航班号、出发机场、计划起飞时刻都相同，说明是重复上报的行
_DUPLICATE_KEYS = ["FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Origin", "CRSDepTime"]

_INT_COLUMNS = ["day_of_week", "flight_number", "crs_dep_time", "crs_arr_time"]
_FLOAT_COLUMNS = ["crs_elapsed_time", "distance", *(name for name, kind in OUTCOME_COLUMNS.items() if kind == "float")]


def _number(raw: pd.DataFrame, name: str) -> pd.Series:
    """原始列取成数值，非数字或缺失都记为 NaN，后面的比较就不会因为类型报错。"""
    return pd.to_numeric(raw[name], errors="coerce")


def _valid_hhmm(values: pd.Series) -> pd.Series:
    """合法的 hhmm：整数、0 到 2400 之间，且分钟部分不超过 59。

    2400 是合法的 24:00（当天的结束，也等于次日 0 点）；1060（分钟 60）不合法；
    小数（如 830.5）、无穷大和缺失都不合法。
    """
    return values.notna() & values.between(0, 2400) & (values % 100 <= 59) & (values % 1 == 0)


def _minutes(hhmm: pd.Series) -> pd.Series:
    """hhmm → 距当天 0 点的分钟数。2400 记作 1440（次日 0 点），这样跨天信息不会丢。"""
    return (hhmm // 100) * 60 + hhmm % 100


def add_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    """加上 crs_dep_ts、crs_arr_ts、clock_shift_min、act_dep_ts、act_arr_ts 五列。

    计划到达的日期：到达时刻的 hhmm 可能已经是第二天，用 起飞分钟 + 计划时长 − 到达分钟
    是否接近 1440 的整数倍来判断跨了几天（时差只有几小时，不会影响四舍五入）。
    2400 在 _minutes 里记成 1440 分钟，所以计划起飞是 24:00 时时间戳落在次日 0 点。
    """
    dep, arr = _minutes(df["crs_dep_time"]), _minutes(df["crs_arr_time"])
    elapsed = df["crs_elapsed_time"].fillna((arr - dep) % 1440)
    days = ((dep + elapsed - arr) / 1440).round().clip(lower=0)
    df["crs_dep_ts"] = df["flight_date"] + pd.to_timedelta(dep, unit="m")
    df["crs_arr_ts"] = df["flight_date"] + pd.to_timedelta(arr + 1440 * days, unit="m")
    df["clock_shift_min"] = (df["crs_arr_ts"] - df["crs_dep_ts"]).dt.total_seconds() / 60 - elapsed
    df["act_dep_ts"] = df["crs_dep_ts"] + pd.to_timedelta(df["dep_delay"], unit="m")
    df["act_arr_ts"] = df["crs_arr_ts"] + pd.to_timedelta(df["arr_delay"], unit="m")
    return df


def anomaly_flags(raw: pd.DataFrame) -> pd.DataFrame:
    """逐行标记异常。返回与 raw 行数、索引相同的布尔表，列为 ANOMALY_RULES：

    duplicate    FlightDate、Reporting_Airline、Flight_Number_Reporting_Airline、Origin、CRSDepTime
                 都相同的重复行（第一次出现的不算）
    bad_time     CRSDepTime 或 CRSArrTime 缺失、不是整数、或不是合法的 hhmm
                 （应在 0–2400 之间且分钟不超过 59；2400 合法，1060、小数、无穷大不合法）
    bad_distance Distance 缺失、不是有限数，或不大于 0
    bad_duration CRSElapsedTime 有值但不是有限的正数（缺失算正常，不标异常）
    """
    dep, arr = _number(raw, "CRSDepTime"), _number(raw, "CRSArrTime")
    distance = _number(raw, "Distance")
    elapsed = _number(raw, "CRSElapsedTime")
    flags = pd.DataFrame(
        {
            "duplicate": raw.duplicated(subset=_DUPLICATE_KEYS, keep="first").to_numpy(),
            "bad_time": ~(_valid_hhmm(dep) & _valid_hhmm(arr)).to_numpy(),
            "bad_distance": ~(np.isfinite(distance) & (distance > 0)).to_numpy(),
            # 计划时长缺失是正常情况（清洗时用时刻反推），不算异常；有值却不是有限的正数才是异常
            "bad_duration": (elapsed.notna() & ~(np.isfinite(elapsed) & (elapsed > 0))).to_numpy(),
        },
        index=raw.index,
    )
    return flags[ANOMALY_RULES]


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
        & df["dep_delay"].notna()
        & df[_INT_COLUMNS].notna().all(axis=1)
    )
    flags = attempt(anomaly_flags, raw)
    if flags is not None:
        has_label &= ~flags[ANOMALY_RULES].any(axis=1).to_numpy()
    df = df.loc[has_label].copy()

    df[_INT_COLUMNS] = df[_INT_COLUMNS].astype("int64")
    df[_FLOAT_COLUMNS] = df[_FLOAT_COLUMNS].astype("float64")
    df["flight_date"] = pd.to_datetime(df["flight_date"])
    df = add_timestamps(df)
    df[TARGET] = (df["arr_delay"] >= DELAY_THRESHOLD_MIN).astype("int64")
    return df[list(CLEAN_COLUMNS)].reset_index(drop=True)
