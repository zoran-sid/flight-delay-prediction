"""各阶段之间交接的表结构（契约）与校验函数。

维护：ZC。改动走 contract PR（docs/contracts.md 第 9 节）。
每个阶段写文件前调用对应的 validate_*，下游就可以放心按这里的列名开发。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

# ---------------------------------------------------------------- 原始表
# BTS 文件共 110 列，只读取下面这些。键是 BTS 列名，值是清洗表列名。
RAW_RENAME = {
    "FlightDate": "flight_date",
    "DayOfWeek": "day_of_week",
    "Reporting_Airline": "carrier",
    "Tail_Number": "tail_number",
    "Flight_Number_Reporting_Airline": "flight_number",
    "Origin": "origin",
    "OriginState": "origin_state",
    "Dest": "dest",
    "DestState": "dest_state",
    "CRSDepTime": "crs_dep_time",
    "CRSArrTime": "crs_arr_time",
    "CRSElapsedTime": "crs_elapsed_time",
    "Distance": "distance",
    "DepDelay": "dep_delay",
    "TaxiOut": "taxi_out",
    "ArrDelay": "arr_delay",
    "AirTime": "air_time",
    "CarrierDelay": "carrier_delay",
    "WeatherDelay": "weather_delay",
    "NASDelay": "nas_delay",
    "SecurityDelay": "security_delay",
    "LateAircraftDelay": "late_aircraft_delay",
}
# 只在清洗和质量报告中使用、不进入清洗表的原始列
RAW_EXTRA = [
    "Year",
    "Month",
    "DayofMonth",
    "DepTime",
    "DepDel15",
    "ArrTime",
    "ArrDel15",
    "Cancelled",
    "CancellationCode",
    "Diverted",
    "ActualElapsedTime",
]
RAW_COLUMNS = [*RAW_RENAME, *RAW_EXTRA]
RAW_TEXT_COLUMNS = [
    "FlightDate",
    "Reporting_Airline",
    "Tail_Number",
    "Origin",
    "OriginState",
    "Dest",
    "DestState",
    "CancellationCode",
]

# ---------------------------------------------------------------- 清洗表
KEYS = ["flight_id", "flight_date"]
TARGET = "is_delayed"

# 起飞前已知的计划信息：可以直接做特征
SCHEDULE_COLUMNS = {
    "day_of_week": "int",  # 1 = 周一 … 7 = 周日
    "carrier": "str",
    "tail_number": "str",  # 可缺失
    "flight_number": "int",
    "origin": "str",
    "origin_state": "str",
    "dest": "str",
    "dest_state": "str",
    "crs_dep_time": "int",  # 当地时间 hhmm
    "crs_arr_time": "int",  # 当地时间 hhmm
    "crs_dep_ts": "datetime",  # 计划起飞时刻（出发地时钟）
    "crs_arr_ts": "datetime",  # 计划到达时刻（到达地时钟）
    "clock_shift_min": "float",  # 到达地时钟比出发地时钟快多少分钟（时差）
    "crs_elapsed_time": "float",  # 分钟，可缺失
    "distance": "float",  # 英里
}
# 事后字段：起飞或到达之后才知道。只有当对应的事件在预测时点之前已经发生时才能使用
OUTCOME_COLUMNS = {
    "act_dep_ts": "datetime",  # 实际起飞时刻（出发地时钟）
    "act_arr_ts": "datetime",  # 实际到达时刻（到达地时钟）
    "dep_delay": "float",
    "taxi_out": "float",
    "arr_delay": "float",
    "air_time": "float",
    "carrier_delay": "float",  # 五个原因字段仅在延误航班上有值
    "weather_delay": "float",
    "nas_delay": "float",
    "security_delay": "float",
    "late_aircraft_delay": "float",
}
CLEAN_COLUMNS = {
    "flight_id": "int",
    "flight_date": "datetime",
    **SCHEDULE_COLUMNS,
    **OUTCOME_COLUMNS,
    TARGET: "int",
}
CLEAN_NON_NULL = [
    "flight_id",
    "flight_date",
    "day_of_week",
    "carrier",
    "flight_number",
    "origin",
    "dest",
    "crs_dep_time",
    "crs_arr_time",
    "crs_dep_ts",
    "crs_arr_ts",
    "clock_shift_min",
    "distance",
    "act_dep_ts",
    "act_arr_ts",
    "dep_delay",
    "arr_delay",
    TARGET,
]

# ---------------------------------------------------------------- 预测表
SPLITS = ("train", "valid", "test")
PREDICTION_COLUMNS = ["flight_id", "model", "split", "y_true", "y_prob"]

# 名字上就能看出是结果字段的列，任何大小写写法都不允许出现在特征里
_LEAK_NAMES = {name.lower() for name in OUTCOME_COLUMNS} | {
    name.lower() for name, clean in RAW_RENAME.items() if clean in OUTCOME_COLUMNS
} | {name.lower() for name in RAW_EXTRA if name not in ("Year", "Month", "DayofMonth")}


class ContractError(ValueError):
    """表不符合契约。"""


def feature_columns(features: pd.DataFrame) -> list[str]:
    """特征表中除主键和标签以外的列。"""
    return [c for c in features.columns if c not in (*KEYS, TARGET)]


def _require(df: pd.DataFrame, columns, table: str) -> None:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ContractError(f"{table}缺少列：{', '.join(missing)}")


def _kind_ok(series: pd.Series, kind: str) -> bool:
    if kind == "int":
        return ptypes.is_integer_dtype(series)
    if kind == "float":
        return ptypes.is_numeric_dtype(series) and not ptypes.is_bool_dtype(series)
    if kind == "datetime":
        return ptypes.is_datetime64_any_dtype(series)
    return ptypes.is_string_dtype(series) or ptypes.is_object_dtype(series)


def _require_binary(series: pd.Series, name: str, table: str) -> None:
    if series.isna().any() or not series.isin([0, 1]).all():
        raise ContractError(f"{table}的 {name} 只能取 0 或 1，且不能缺失")


def _require_unique(df: pd.DataFrame, columns: list[str], table: str) -> None:
    if df.duplicated(columns).any():
        raise ContractError(f"{table}的 {' + '.join(columns)} 必须唯一")


def validate_clean(clean: pd.DataFrame) -> pd.DataFrame:
    """检查清洗表；通过时原样返回。"""
    table = "清洗表"
    _require(clean, CLEAN_COLUMNS, table)
    for name, kind in CLEAN_COLUMNS.items():
        if not _kind_ok(clean[name], kind):
            raise ContractError(f"{table}的 {name} 应为 {kind}，实际为 {clean[name].dtype}")
    for name in CLEAN_NON_NULL:
        if clean[name].isna().any():
            raise ContractError(f"{table}的 {name} 不能缺失")
    _require_unique(clean, ["flight_id"], table)
    _require_binary(clean[TARGET], TARGET, table)
    return clean


def validate_features(features: pd.DataFrame) -> pd.DataFrame:
    """检查特征表；通过时原样返回。"""
    table = "特征表"
    _require(features, [*KEYS, TARGET], table)
    _require_unique(features, ["flight_id"], table)
    _require_binary(features[TARGET], TARGET, table)
    if not ptypes.is_datetime64_any_dtype(features["flight_date"]):
        raise ContractError(f"{table}的 flight_date 应为日期类型")
    columns = feature_columns(features)
    if not columns:
        raise ContractError(f"{table}没有特征列")
    leaks = [c for c in columns if c.lower() in _LEAK_NAMES]
    if leaks:
        raise ContractError(f"{table}包含起飞后才知道的字段：{', '.join(leaks)}")
    for name in columns:
        if not (ptypes.is_numeric_dtype(features[name]) or ptypes.is_bool_dtype(features[name])):
            raise ContractError(f"{table}的 {name} 应为数值，实际为 {features[name].dtype}")
    values = features[columns].to_numpy(dtype="float64")
    if not np.isfinite(values).all():
        bad = [c for c in columns if not np.isfinite(features[c].to_numpy(dtype="float64")).all()]
        raise ContractError(f"{table}含缺失或无穷值：{', '.join(bad)}")
    return features


def validate_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    """检查预测表；通过时原样返回。"""
    table = "预测表"
    _require(predictions, PREDICTION_COLUMNS, table)
    extra = [c for c in predictions.columns if c not in PREDICTION_COLUMNS]
    if extra:
        raise ContractError(f"{table}有多余的列：{', '.join(extra)}")
    unknown = sorted(set(predictions["split"]) - set(SPLITS))
    if unknown:
        raise ContractError(f"{table}的 split 只能是 {SPLITS}，出现了 {unknown}")
    _require_binary(predictions["y_true"], "y_true", table)
    prob = predictions["y_prob"]
    if prob.isna().any() or (prob < 0).any() or (prob > 1).any():
        raise ContractError(f"{table}的 y_prob 必须在 0 到 1 之间，且不能缺失")
    _require_unique(predictions, ["flight_id", "model", "split"], table)
    return predictions
