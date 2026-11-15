"""第二轮审计表：时钟推算与样本人群。维护：YHT。

两张表都是“说明数据能做什么、不能做什么”的证据，不参与建模：

- clock_audit：计划时长缺失、hhmm 书写、时差是否整小时、跨午夜、长延误各有多少行，
  每行带一个能定位到具体航班的 flight_id 例子（没有命中的检查项为空）。
- cohort_audit：按全体、时间切分和月份列出原始、取消、改航、可建模数量与排除比例，
  用来核对“每 4 天取 1 天”的抽样在切分和月份上有没有偏。

可建模（modellable）的口径直接沿用清洗表的 flight_id：清洗表留下的行就是能进模型的航班，
这样审计表与 artifacts/real/clean.parquet 一定对得上，不另写一套筛选规则。
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _first_id(ids: pd.Series | np.ndarray, hit: np.ndarray) -> object:
    """第一个命中位置对应的 flight_id；没有命中的行给空值。"""
    positions = np.flatnonzero(hit)
    if positions.size == 0:
        return pd.NA
    return int(np.asarray(ids)[positions[0]])


def _bad_hhmm_format(values: pd.Series) -> pd.Series:
    """有值、但写不成整数分钟的时刻：小数（830.5）或无穷大。缺失不在这里报。"""
    present = values.notna()
    finite = np.isfinite(values)
    return (present & ~finite) | (present & finite & (values % 1 != 0))


def _audit_rows(table: str, checks: list[tuple[str, int, np.ndarray]], ids, total: int) -> pd.DataFrame:
    """把 (检查项, 行数, 命中掩码) 拼成审计表的一块。"""
    rows = [
        {
            "table": table,
            "check": check,
            "rows": int(count),
            "share_of_table": count / total if total else np.nan,
            "example_flight_id": _first_id(ids, hit),
        }
        for check, count, hit in checks
    ]
    return pd.DataFrame(rows)


def _inbound_checks(clean: pd.DataFrame) -> list[tuple[str, int, np.ndarray]]:
    """同一天、同一机尾号的“上一段”是否可用，按清洗表的位置返回掩码。

    与 features/inbound.py 的排序口径相同：先按 tail_number、flight_date、计划起飞时刻排，
    再取前一行当上一段。这里只做统计，不生成特征。顺序翻转的意思是：把前一段的计划起飞
    换到本段的机场时钟后反而晚于本段计划起飞，说明按当地时刻排序把两段的先后关系排反了。
    """
    legs = clean.reset_index(drop=True)[
        ["tail_number", "flight_date", "origin", "dest", "crs_dep_ts", "crs_arr_ts", "clock_shift_min"]
    ].copy()
    legs["_position"] = np.arange(len(legs))
    legs = legs.sort_values(["tail_number", "flight_date", "crs_dep_ts"], kind="stable", na_position="last")
    grouped = legs.groupby(["tail_number", "flight_date"], sort=False)
    previous = grouped[["dest", "crs_dep_ts", "crs_arr_ts", "clock_shift_min"]].shift()

    has_previous = previous["dest"].notna()
    connected = has_previous & (previous["dest"] == legs["origin"])
    ground = (legs["crs_dep_ts"] - previous["crs_arr_ts"]).dt.total_seconds() / 60.0
    # 时差缺失（数据里没有）时按 0 处理，只为比较排序先后；NaN 直接进 to_timedelta 会触发 pandas 的 cast 警告
    shift_known = previous["clock_shift_min"].notna()
    previous_dep_local = previous["crs_dep_ts"] + pd.to_timedelta(
        previous["clock_shift_min"].where(shift_known, 0.0), unit="m"
    )
    flipped = connected & (ground < 0) & (previous_dep_local > legs["crs_dep_ts"])

    flags = {
        "same_day_predecessor": has_previous,
        "no_same_day_predecessor": ~has_previous,
        "unconnected_same_day_predecessor": has_previous & ~connected,
        "early_departure_without_predecessor": ~has_previous & (legs["crs_dep_ts"].dt.hour < 6),
        "predecessor_with_negative_scheduled_ground_time": connected & (ground < 0),
        "predecessor_order_flip_after_clock_shift": flipped,
    }
    checks = []
    for name, mask in flags.items():
        aligned = np.zeros(len(legs), dtype=bool)
        aligned[legs["_position"].to_numpy()] = mask.to_numpy()
        checks.append((name, int(aligned.sum()), aligned))
    return checks


def clock_audit(raw: pd.DataFrame, clean: pd.DataFrame) -> pd.DataFrame:
    """时钟与时间字段的审计。列：table、check、rows、share_of_table、example_flight_id。

    table="raw" 的行以原始表为分母，table="clean" 的行以清洗表为分母。
    时差 clock_shift_min = (计划到达 − 计划起飞) − 计划时长，两个时刻分别在到达地、出发地的当地时钟上，
    所以只有时差是 60 分钟的整数倍时才说明两个机场的时区差被完整解释。
    clean 块的后 6 行统计同机同日“上一段”是否可用：4 天抽样让前一天的数据整体缺失，
    当天第一段拿不到来程；即使有上一段，也可能前后机场接不上或计划过站时间为负。
    """
    raw_ids = np.arange(len(raw))
    dep = pd.to_numeric(raw["CRSDepTime"], errors="coerce")
    arr = pd.to_numeric(raw["CRSArrTime"], errors="coerce")
    elapsed = pd.to_numeric(raw["CRSElapsedTime"], errors="coerce")
    bad_format = _bad_hhmm_format(dep) | _bad_hhmm_format(arr)
    missing_hhmm = raw["CRSDepTime"].isna() | raw["CRSArrTime"].isna()
    raw_checks = [
        ("flights", len(raw), np.zeros(len(raw), dtype=bool)),
        ("missing_scheduled_duration", int(elapsed.isna().sum()), elapsed.isna().to_numpy()),
        ("hhmm_present_but_not_integer", int(bad_format.sum()), bad_format.to_numpy()),
        ("hhmm_missing", int(missing_hhmm.sum()), missing_hhmm.to_numpy()),
    ]

    shift = clean["clock_shift_min"]
    residual = (shift - 60 * (shift / 60).round()).abs()
    dep_ts, arr_ts = clean["crs_dep_ts"], clean["crs_arr_ts"]
    act_dep, act_arr = clean["act_dep_ts"], clean["act_arr_ts"]
    # clock_shift_min 是“到达地时钟 − 出发地时钟”，把实际到达换到出发地时钟要减掉它；
    # 换到同一时钟后仍然早于起飞，才是真的出现负的飞行时间。
    arr_on_origin = act_arr - pd.to_timedelta(shift, unit="m")
    clean_checks = [
        ("flights", len(clean), np.zeros(len(clean), dtype=bool)),
        ("non_integer_clock_shift", int((shift % 60 != 0).sum()), (shift % 60 != 0).to_numpy()),
        ("clock_shift_residual_over_5min", int((residual > 5).sum()), (residual > 5).to_numpy()),
        ("clock_shift_residual_over_10min", int((residual > 10).sum()), (residual > 10).to_numpy()),
        ("clock_shift_abs_at_least_12h", int((shift.abs() >= 720).sum()), (shift.abs() >= 720).to_numpy()),
        (
            "arrival_next_day",
            int((arr_ts.dt.normalize() > clean["flight_date"]).sum()),
            (arr_ts.dt.normalize() > clean["flight_date"]).to_numpy(),
        ),
        ("departure_2200_or_later", int((clean["crs_dep_time"] >= 2200).sum()), (clean["crs_dep_time"] >= 2200).to_numpy()),
        (
            "arrival_delay_at_least_6h",
            int((clean["arr_delay"] >= 360).sum()),
            (clean["arr_delay"] >= 360).to_numpy(),
        ),
        (
            "arrival_delay_at_least_24h",
            int((clean["arr_delay"] >= 1440).sum()),
            (clean["arr_delay"] >= 1440).to_numpy(),
        ),
        (
            "actual_arrival_before_departure_raw_clock",
            int((act_arr < act_dep).sum()),
            (act_arr < act_dep).to_numpy(),
        ),
        (
            "actual_arrival_before_departure_after_clock_shift",
            int((arr_on_origin < act_dep).sum()),
            (arr_on_origin < act_dep).to_numpy(),
        ),
    ]
    clean_checks += _inbound_checks(clean)
    return pd.concat(
        [
            _audit_rows("raw", raw_checks, raw_ids, len(raw)),
            _audit_rows("clean", clean_checks, clean["flight_id"], len(clean)),
        ],
        ignore_index=True,
    )


def cohort_audit(raw: pd.DataFrame, clean: pd.DataFrame) -> pd.DataFrame:
    """样本人群审计。列：group、period、flights、cancelled、diverted、modellable、excluded、exclude_rate。

    group="total" 一行全体，group="split" 三行 train/valid/test，group="month" 每月一行。
    excluded = flights − modellable（取消、改航，以及其它没有可比较标签的行），exclude_rate = excluded / flights。
    切分用 evaluation.split.assign_split，与特征、训练阶段同一套日期边界。
    """
    from ..evaluation.split import assign_split  # 延迟导入：切分定义只有一处，避免两套边界

    cancelled = (raw["Cancelled"].fillna(0) == 1).to_numpy()
    diverted = (raw["Diverted"].fillna(0) == 1).to_numpy()
    modellable = np.zeros(len(raw), dtype=bool)
    modellable[np.asarray(clean["flight_id"], dtype="int64")] = True
    frame = pd.DataFrame(
        {
            "month": pd.to_datetime(raw["FlightDate"]).dt.strftime("%Y-%m").to_numpy(),
            "split": assign_split(raw["FlightDate"]).to_numpy(),
            "cancelled": cancelled,
            "diverted": diverted,
            "modellable": modellable,
        }
    )

    def summarise(part: pd.DataFrame) -> dict:
        flights = len(part)
        excluded = flights - int(part["modellable"].sum())
        return {
            "flights": flights,
            "cancelled": int(part["cancelled"].sum()),
            "diverted": int(part["diverted"].sum()),
            "modellable": int(part["modellable"].sum()),
            "excluded": excluded,
            "exclude_rate": excluded / flights if flights else np.nan,
        }

    rows = [{"group": "total", "period": "all", **summarise(frame)}]
    for split in ["train", "valid", "test"]:
        rows.append({"group": "split", "period": split, **summarise(frame[frame["split"] == split])})
    for month, part in frame.groupby("month", sort=True):
        rows.append({"group": "month", "period": month, **summarise(part)})
    return pd.DataFrame(rows)[
        ["group", "period", "flights", "cancelled", "diverted", "modellable", "excluded", "exclude_rate"]
    ]
