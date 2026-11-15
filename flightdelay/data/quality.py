"""数据质量统计。维护：YHT。"""

from __future__ import annotations

import pandas as pd

from ..config import DELAY_THRESHOLD_MIN


def missing_summary(raw: pd.DataFrame) -> pd.DataFrame:
    """每个原始列的缺失行数与缺失率，缺失多的在前。"""
    missing = raw.isna().sum()
    table = pd.DataFrame(
        {"column": missing.index, "missing": missing.to_numpy(), "missing_rate": missing.to_numpy() / max(len(raw), 1)}
    )
    return table.sort_values(["missing", "column"], ascending=[False, True]).reset_index(drop=True)


def status_summary(raw: pd.DataFrame) -> pd.DataFrame:
    """航班总数、取消、改航、有标签的航班数，以及有标签航班中的延误率。"""
    cancelled = raw["Cancelled"].fillna(0) == 1
    diverted = raw["Diverted"].fillna(0) == 1
    labelled = ~cancelled & ~diverted & raw["ArrDelay"].notna()
    delayed = raw.loc[labelled, "ArrDelay"] >= DELAY_THRESHOLD_MIN
    rows = {
        "flights": len(raw),
        "cancelled": int(cancelled.sum()),
        "diverted": int(diverted.sum()),
        "labelled": int(labelled.sum()),
        "delayed": int(delayed.sum()),
    }
    table = pd.DataFrame({"item": list(rows), "count": list(rows.values())})
    table["share_of_flights"] = table["count"] / max(len(raw), 1)
    return table


def daily_coverage(raw: pd.DataFrame) -> pd.DataFrame:
    """每天一行，按日期排序，用来检查有没有缺天、航班量是否异常。

    列：flight_date（与原始 FlightDate 相同的文本）、flights 航班数、carriers 当天出现的航司数、
    cancelled 取消航班数、cancel_rate = cancelled / flights。
    """
    # 只保留三列再分组：日期一列做键，航司一列用来数不同航司，取消标记一列用来求和。
    # FlightDate 是 "YYYY-MM-DD" 文本，按文本排序就是按日期排序，所以输出里原样保留，不转成日期类型。
    frame = pd.DataFrame(
        {
            "flight_date": raw["FlightDate"].to_numpy(),
            "carrier": raw["Reporting_Airline"].to_numpy(),
            "cancelled": (raw["Cancelled"].fillna(0) == 1).to_numpy(),
        }
    )
    table = frame.groupby("flight_date", sort=True, as_index=False).agg(
        flights=("carrier", "size"),
        carriers=("carrier", "nunique"),
        cancelled=("cancelled", "sum"),
    )
    table["cancel_rate"] = table["cancelled"] / table["flights"]
    return table[["flight_date", "flights", "carriers", "cancelled", "cancel_rate"]]


def label_check(raw: pd.DataFrame) -> pd.DataFrame:
    """核对我们的标签与 BTS 自带的 ArrDel15 是否一致。只看未取消、未改航的航班。

    返回两列 item、count，共三行：
    agree      ArrDelay 不缺失，且 (ArrDelay >= 15) 与 ArrDel15 相同
    disagree   ArrDelay 不缺失，但两者不同
    unlabelled ArrDelay 缺失

    重新生成数据时没有用 BTS 的 ArrDel15，标签是从 ArrDelay 自己算的；这张表用数据自带的判断反过来验证我们没算错。
    """
    kept = (raw["Cancelled"].fillna(0) != 1) & (raw["Diverted"].fillna(0) != 1)
    has_delay = raw["ArrDelay"].notna()
    ours = raw["ArrDelay"] >= DELAY_THRESHOLD_MIN
    bts = raw["ArrDel15"].fillna(0) == 1
    same = ours == bts
    rows = {
        "agree": int((kept & has_delay & same).sum()),
        "disagree": int((kept & has_delay & ~same).sum()),
        "unlabelled": int((kept & ~has_delay).sum()),
    }
    return pd.DataFrame({"item": list(rows), "count": list(rows.values())})


def monthly_summary(raw: pd.DataFrame) -> pd.DataFrame:
    """每月一行，用来看季节差异（选做）。

    列：month（"YYYY-MM"）、flights 航班数、cancelled 取消航班数、cancel_rate、
    delay_rate 有标签航班中到达延误不少于 15 分钟的比例。

    取消和改航的航班没有标签，所以 delay_rate 的分母是“有标签航班”，与 status_summary 的口径一致。
    """
    cancelled = raw["Cancelled"].fillna(0) == 1
    diverted = raw["Diverted"].fillna(0) == 1
    labelled = ~cancelled & ~diverted & raw["ArrDelay"].notna()
    frame = pd.DataFrame(
        {
            "month": pd.to_datetime(raw["FlightDate"]).dt.strftime("%Y-%m").to_numpy(),
            "cancelled": cancelled.to_numpy(),
            "labelled": labelled.to_numpy(),
            "delayed": (labelled & (raw["ArrDelay"] >= DELAY_THRESHOLD_MIN)).to_numpy(),
        }
    )
    table = frame.groupby("month", sort=True, as_index=False).agg(
        flights=("cancelled", "size"),
        cancelled=("cancelled", "sum"),
        labelled=("labelled", "sum"),
        delayed=("delayed", "sum"),
    )
    table["cancel_rate"] = table["cancelled"] / table["flights"]
    table["delay_rate"] = table["delayed"] / table["labelled"]
    return table[["month", "flights", "cancelled", "cancel_rate", "delay_rate"]]
