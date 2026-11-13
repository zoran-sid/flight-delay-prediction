"""来程飞机特征：这架飞机的上一段现在怎么样了。维护：ZC。

延误最主要的来源是“飞机晚到”：上一段晚到，这一段就很难准点起飞。预测时点 T（计划起飞前
LEAD_MINUTES 分钟）时，上一段可能已经到达、还在飞、或者还没起飞，三种情况下能知道的信息不同。
这一组是全项目最有用的特征，也最容易泄漏：只能用 T 之前已经发生的事。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import LEAD_MINUTES

_PREVIOUS = ["dest", "crs_dep_ts", "act_dep_ts", "crs_arr_ts", "act_arr_ts", "clock_shift_min", "dep_delay", "arr_delay"]


def _minutes(delta: pd.Series) -> pd.Series:
    return delta.dt.total_seconds() / 60

INBOUND_COLUMNS = ["leg_of_day", "tail_flights_that_day", "inbound_state", "inbound_delay", "inbound_sched_gap"]


def inbound_features(clean: pd.DataFrame, lead_minutes: int = LEAD_MINUTES) -> pd.DataFrame:
    """返回与 clean 行数、索引相同的表，列为 INBOUND_COLUMNS。

    把同一 tail_number、同一 flight_date 的航班按 crs_dep_ts 排序：
        leg_of_day             本航班是这架飞机当天的第几段（从 1 开始）
        tail_flights_that_day  这架飞机当天的航段总数
    tail_number 缺失的航班：这两列都取 1，下面三列都取 0。

    “上一段”指排序后紧挨着的前一个航班，并且它的到达机场就是本航班的出发机场；
    当天第一段、或前一个航班到的不是本机场，都算没有上一段。
    记 T = 本航班 crs_dep_ts − lead_minutes 分钟（本机场时钟）；lead_minutes 默认是全组约定的 LEAD_MINUTES，
    只有做“提前量曲线”实验时才传别的值。上一段的时刻换到本机场时钟：
        到达：上一段的 crs_arr_ts、act_arr_ts 本来就是本机场时钟
        起飞：上一段的 crs_dep_ts、act_dep_ts 各加上它的 clock_shift_min 分钟

        inbound_state      0 没有上一段
                           3 已到达：上一段实际到达 < T
                           2 在途：未到达，但上一段实际起飞（本机场时钟）< T
                           1 未起飞：其余情况
        inbound_delay      状态 3：上一段的 arr_delay
                           状态 2：上一段的 dep_delay
                           状态 1：max(0, T − 上一段计划起飞（本机场时钟）)，单位分钟，即“到 T 为止已经晚了多久”
                           状态 0：0
        inbound_sched_gap  本航班 crs_dep_ts − 上一段 crs_arr_ts，单位分钟（计划过站时间）；状态 0 取 0

    注意：比较都用严格小于；不能因为“后来知道”上一段晚到了多少，就在状态 1、2 时使用它的 arr_delay。
    全量 176 万行应在一分钟内算完：用排序加 groupby().shift()，不要逐行循环。
    """
    out = pd.DataFrame(
        {"leg_of_day": 1, "tail_flights_that_day": 1, "inbound_state": 0, "inbound_delay": 0.0, "inbound_sched_gap": 0.0},
        index=clean.index,
    )
    # 没有尾号的航班保持默认值；其余按 飞机、日期、计划起飞时刻 排好，组内上一行就是“前一个航班”
    legs = clean[clean["tail_number"].notna()].sort_values(["tail_number", "flight_date", "crs_dep_ts"], kind="stable")
    by_aircraft_day = legs.groupby(["tail_number", "flight_date"], sort=False)
    out.loc[legs.index, "leg_of_day"] = (by_aircraft_day.cumcount() + 1).to_numpy()
    out.loc[legs.index, "tail_flights_that_day"] = by_aircraft_day["origin"].transform("size").to_numpy()

    previous = by_aircraft_day[_PREVIOUS].shift()  # 每组第一行没有前一个航班，全为缺失
    connects = previous["dest"].notna() & (previous["dest"] == legs["origin"])
    prediction_time = legs["crs_dep_ts"] - pd.Timedelta(minutes=lead_minutes)

    # 上一段的起飞发生在另一个机场，先换到本机场的时钟；到达本来就在本机场
    to_local = pd.to_timedelta(previous["clock_shift_min"], unit="m")
    previous_sched_dep = previous["crs_dep_ts"] + to_local
    previous_act_dep = previous["act_dep_ts"] + to_local

    arrived = connects & (previous["act_arr_ts"] < prediction_time)
    airborne = connects & ~arrived & (previous_act_dep < prediction_time)
    waiting = connects & ~arrived & ~airborne
    late_so_far = _minutes(prediction_time - previous_sched_dep).clip(lower=0)

    states = [arrived, airborne, waiting]
    out.loc[legs.index, "inbound_state"] = np.select(states, [3, 2, 1], 0)
    out.loc[legs.index, "inbound_delay"] = np.select(
        states, [previous["arr_delay"], previous["dep_delay"], late_so_far], 0.0
    )
    out.loc[legs.index, "inbound_sched_gap"] = np.where(
        connects, _minutes(legs["crs_dep_ts"] - previous["crs_arr_ts"]), 0.0
    )
    integers = ["leg_of_day", "tail_flights_that_day", "inbound_state"]
    return out.astype({name: "int64" for name in integers})[INBOUND_COLUMNS]
