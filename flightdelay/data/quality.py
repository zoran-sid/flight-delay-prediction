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

    返回两列 item、count，共三行，三行合计等于参与核对的航班数：
    agree      ArrDelay 不缺失，ArrDel15 是 0/1，且 (ArrDelay >= 15) 与 ArrDel15 相同
    disagree   ArrDelay 不缺失，ArrDel15 是 0/1，但两者不同
    unlabelled 没有可比较的一对：ArrDelay 缺失，或 ArrDel15 缺失 / 不是 0、1

    ArrDel15 缺失的飞行没有被算成“一致”。缺失是 BTS 自己的结构性缺失（取消、改航的航班没有到达记录），
    把它填成 0 会伪造一致，所以单独归到 unlabelled；缺失到底有多少行见 label_reference_audit。

    重新生成数据时没有用 BTS 的 ArrDel15，标签是从 ArrDelay 自己算的；这张表用数据自带的判断反过来验证我们没算错。
    """
    kept = (raw["Cancelled"].fillna(0) != 1) & (raw["Diverted"].fillna(0) != 1)
    has_delay = raw["ArrDelay"].notna()
    reference = pd.to_numeric(raw["ArrDel15"], errors="coerce")
    has_reference = reference.isin([0, 1])
    ours = raw["ArrDelay"] >= DELAY_THRESHOLD_MIN
    comparable = kept & has_delay & has_reference
    same = ours == (reference == 1)
    rows = {
        "agree": int((comparable & same).sum()),
        "disagree": int((comparable & ~same).sum()),
        "unlabelled": int((kept & ~comparable).sum()),
    }
    return pd.DataFrame({"item": list(rows), "count": list(rows.values())})


def label_reference_audit(raw: pd.DataFrame) -> pd.DataFrame:
    """BTS 自带 ArrDel15 的独立质量表：缺失、非法值和真分歧各有多少行。

    列：check 检查项、rows 行数、share_of_flights = rows / 原始航班总数。
    这张表和 label_check 分开：label_check 只回答“我们能比的那部分一致吗”，
    这张表回答“参考标签本身缺了多少、缺在哪里”，缺失不能被当成一致。
    """
    cancelled = raw["Cancelled"].fillna(0) == 1
    diverted = raw["Diverted"].fillna(0) == 1
    arr_delay = pd.to_numeric(raw["ArrDelay"], errors="coerce")
    reference = pd.to_numeric(raw["ArrDel15"], errors="coerce")
    has_delay = arr_delay.notna()
    has_reference = reference.notna()
    valid_reference = reference.isin([0, 1])
    both = has_delay & valid_reference
    ours = arr_delay >= DELAY_THRESHOLD_MIN
    same = ours == (reference == 1)

    rows = {
        "flights": len(raw),
        "cancelled": int(cancelled.sum()),
        "diverted": int(diverted.sum()),
        "reference_missing": int((~has_reference).sum()),
        "reference_outside_0_1": int((has_reference & ~valid_reference).sum()),
        "reference_missing_on_completed_flight": int((~has_reference & ~cancelled & ~diverted).sum()),
        "cancelled_or_diverted_with_reference": int(((cancelled | diverted) & has_reference).sum()),
        "arr_delay_missing": int((~has_delay).sum()),
        "reference_present_but_arr_delay_missing": int((has_reference & ~has_delay).sum()),
        "arr_delay_present_but_reference_missing": int((has_delay & ~has_reference).sum()),
        "comparable": int(both.sum()),
        "agree": int((both & same).sum()),
        "disagree": int((both & ~same).sum()),
    }
    table = pd.DataFrame({"check": list(rows), "rows": list(rows.values())})
    table["share_of_flights"] = table["rows"] / max(len(raw), 1)
    return table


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
