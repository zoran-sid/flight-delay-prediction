"""拥堵特征：同一机场同一小时计划了多少航班。只用计划信息。维护：ZC。"""

from __future__ import annotations

import pandas as pd



def congestion_features(clean: pd.DataFrame) -> pd.DataFrame:
    """返回与 clean 行数、索引相同的表，两列（整数，包含航班自己）：

    origin_hour_flights  同一天、同一出发机场、同一计划起飞小时的航班数
    dest_hour_flights    同一天、同一到达机场、同一计划到达小时的航班数

    小时 = hhmm // 100 % 24（2400 记为 0 点）。“同一天”都按 flight_date 算。
    """
    hours = pd.DataFrame(
        {
            "flight_date": clean["flight_date"],
            "origin": clean["origin"],
            "dest": clean["dest"],
            "dep_hour": clean["crs_dep_time"] // 100 % 24,
            "arr_hour": clean["crs_arr_time"] // 100 % 24,
        }
    )
    departures = hours.groupby(["flight_date", "origin", "dep_hour"])["origin"].transform("size")
    arrivals = hours.groupby(["flight_date", "dest", "arr_hour"])["dest"].transform("size")
    return pd.DataFrame(
        {"origin_hour_flights": departures.astype("int64"), "dest_hour_flights": arrivals.astype("int64")},
        index=clean.index,
    )
