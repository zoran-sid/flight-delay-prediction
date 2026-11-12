"""数据质量统计。维护：YHT。"""

from __future__ import annotations

import pandas as pd

from ..config import DELAY_THRESHOLD_MIN
from ..todo import pending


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
    pending("YHT", "daily_coverage 每日覆盖表")


def label_check(raw: pd.DataFrame) -> pd.DataFrame:
    """核对我们的标签与 BTS 自带的 ArrDel15 是否一致。只看未取消、未改航的航班。

    返回两列 item、count，共三行：
    agree      ArrDelay 不缺失，且 (ArrDelay >= 15) 与 ArrDel15 相同
    disagree   ArrDelay 不缺失，但两者不同
    unlabelled ArrDelay 缺失
    """
    pending("YHT", "label_check 标签一致性检查")
