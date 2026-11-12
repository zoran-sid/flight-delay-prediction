"""合成样例：不依赖真实数据和他人代码，就能得到符合契约的各阶段表。

用途有两个：`python main.py all --sample` 几秒内跑通全流程；各模块的单元测试只用这里的表，
上游成员改代码不会让下游的测试失败。数值是随机生成的，**不能写进报告**。

合成航班模仿真实数据的结构：每架飞机一天连续飞几段，上一段晚到会把延误传给下一段；
机场分布在不同时区；延误概率随时刻、航司、机场和坏天气日变化。

维护：ZC。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import DATASET_END, DATASET_START, DELAY_THRESHOLD_MIN, SAMPLE_EVERY_DAYS, SEED
from .evaluation.split import assign_split
from .schema import CLEAN_COLUMNS, KEYS, PREDICTION_COLUMNS, RAW_COLUMNS, RAW_RENAME, TARGET

CARRIERS = ("AA", "DL", "UA", "WN", "B6", "AS", "NK", "F9", "OO", "MQ")
# 机场 → (州, 相对美国东部时间的小时数)
AIRPORTS = {
    "ATL": ("GA", 0),
    "DFW": ("TX", -1),
    "DEN": ("CO", -2),
    "ORD": ("IL", -1),
    "LAX": ("CA", -3),
    "JFK": ("NY", 0),
    "SFO": ("CA", -3),
    "SEA": ("WA", -3),
    "MCO": ("FL", 0),
    "PHX": ("AZ", -2),
    "BOS": ("MA", 0),
    "EWR": ("NJ", 0),
}
BAD_WEATHER_OFFSETS = (100, 200, 348)  # 距 DATASET_START 的天数：两个落在训练期，一个落在测试期
LEGS = 4  # 每架飞机一天最多飞几段
MIN_GROUND_MINUTES = 40  # 过站至少需要的时间；计划过站时间超出的部分可以吸收上一段的延误
_CAUSES = ["carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay"]


def _hhmm(minutes) -> np.ndarray:
    minutes = np.mod(np.asarray(minutes), 1440).astype("int64")
    return minutes // 60 * 100 + minutes % 60


def make_clean(n: int = 12000, seed: int = SEED) -> pd.DataFrame:
    """符合清洗表契约的 n 个合成航班。日期范围和抽样日与真实数据相同。"""
    rng = np.random.default_rng(seed)
    codes = np.array(list(AIRPORTS))
    states = np.array([state for state, _ in AIRPORTS.values()])
    zone = np.array([hours * 60 for _, hours in AIRPORTS.values()])
    k = len(codes)
    chains = n // 2 + 8  # 去掉太晚起飞的航段之后仍然多于 n

    span = (pd.Timestamp(DATASET_END) - pd.Timestamp(DATASET_START)).days
    offset = SAMPLE_EVERY_DAYS * rng.integers(0, span // SAMPLE_EVERY_DAYS + 1, chains)
    carrier_i = rng.choice(len(CARRIERS), chains, p=np.linspace(2.0, 1.0, len(CARRIERS)) / 15.0)
    carrier_effect = rng.normal(0, 0.35, len(CARRIERS))
    origin_effect = rng.normal(0, 0.30, k)
    route = rng.integers(200, 2600, (k, k))
    route = (route + route.T) // 2

    # 每架飞机当天的航线：机场 0 → 1 → … → LEGS
    stops = np.empty((chains, LEGS + 1), dtype="int64")
    stops[:, 0] = rng.integers(0, k, chains)
    for leg in range(LEGS):
        stops[:, leg + 1] = (stops[:, leg] + rng.integers(1, k, chains)) % k
    origin_i, dest_i = stops[:, :-1], stops[:, 1:]
    distance = route[origin_i, dest_i].astype("float64")
    elapsed = np.round(distance / 8 + 40)
    ground = rng.choice(np.arange(45, 125, 5), (chains, LEGS))  # 本段起飞前的计划过站时间

    # 先在统一的参考时钟（东部时间）上排计划，再换成各机场的当地时钟
    dep_ref = np.empty((chains, LEGS))
    dep_ref[:, 0] = rng.integers(60, 132, chains) * 5 - zone[stops[:, 0]]  # 当地 5:00–10:55 出发
    for leg in range(1, LEGS):
        dep_ref[:, leg] = dep_ref[:, leg - 1] + elapsed[:, leg - 1] + ground[:, leg]
    dep_local = dep_ref + zone[origin_i]
    arr_local = dep_ref + elapsed + zone[dest_i]

    # 延误：本段自身的延误，加上上一段晚到、过站时间吸收不了的部分
    bad_day = np.isin(offset, BAD_WEATHER_OFFSETS)
    dep_delay, arr_delay = np.empty((chains, LEGS)), np.empty((chains, LEGS))
    inbound = np.zeros(chains)
    for leg in range(LEGS):
        hour = dep_local[:, leg] // 60
        logit = -1.5 + 0.09 * (hour - 12) + carrier_effect[carrier_i] + origin_effect[origin_i[:, leg]] + 1.2 * bad_day
        own_late = rng.random(chains) < 1 / (1 + np.exp(-logit))
        own = np.where(own_late, 15 + rng.exponential(35, chains), rng.normal(-3, 4, chains))
        carried = np.maximum(inbound - (ground[:, leg] - MIN_GROUND_MINUTES), 0) if leg else 0.0
        dep_delay[:, leg] = np.round(carried + own)
        arr_delay[:, leg] = np.round(dep_delay[:, leg] + rng.normal(-4, 6, chains))
        inbound = arr_delay[:, leg]

    keep = np.flatnonzero((dep_local < 23 * 60).ravel())[:n]
    if len(keep) < n:
        raise ValueError("合成航班不够，请调大 chains")

    def flat(values):
        return np.asarray(values).ravel()[keep]

    def per_chain(values):
        return np.repeat(values, LEGS)[keep]

    late = flat(arr_delay) >= DELAY_THRESHOLD_MIN
    shares = rng.dirichlet([2.0, 0.3, 1.5, 0.05, 2.0], n)
    causes = np.floor(shares * flat(arr_delay)[:, None])
    causes[:, 0] += flat(arr_delay) - causes.sum(axis=1)
    causes[~late] = np.nan

    flight_date = pd.Timestamp(DATASET_START) + pd.to_timedelta(per_chain(offset), unit="D")
    tail = np.array([f"N{i:05d}" for i in per_chain(np.arange(chains))], dtype=object)
    tail[rng.random(n) < 0.01] = None
    crs_dep_ts = flight_date + pd.to_timedelta(flat(dep_local), unit="m")
    crs_arr_ts = flight_date + pd.to_timedelta(flat(arr_local), unit="m")

    clean = pd.DataFrame(
        {
            "flight_date": flight_date,
            "day_of_week": flight_date.day_of_week.to_numpy() + 1,
            "carrier": np.array(CARRIERS)[per_chain(carrier_i)],
            "tail_number": tail,
            "flight_number": rng.integers(1, 3000, n),
            "origin": codes[flat(origin_i)],
            "origin_state": states[flat(origin_i)],
            "dest": codes[flat(dest_i)],
            "dest_state": states[flat(dest_i)],
            "crs_dep_time": _hhmm(flat(dep_local)),
            "crs_arr_time": _hhmm(flat(arr_local)),
            "crs_dep_ts": crs_dep_ts,
            "crs_arr_ts": crs_arr_ts,
            "clock_shift_min": (zone[flat(dest_i)] - zone[flat(origin_i)]).astype("float64"),
            "crs_elapsed_time": flat(elapsed),
            "distance": flat(distance),
            "act_dep_ts": crs_dep_ts + pd.to_timedelta(flat(dep_delay), unit="m"),
            "act_arr_ts": crs_arr_ts + pd.to_timedelta(flat(arr_delay), unit="m"),
            "dep_delay": flat(dep_delay),
            "taxi_out": np.round(10 + rng.gamma(2.0, 4.0, n)),
            "arr_delay": flat(arr_delay),
            "air_time": np.round(flat(elapsed) - 25 + rng.normal(0, 5, n)),
            **{name: causes[:, i] for i, name in enumerate(_CAUSES)},
            TARGET: late.astype("int64"),
        }
    )
    clean = clean.sort_values("crs_dep_ts", kind="stable").reset_index(drop=True)
    clean.insert(0, "flight_id", np.arange(n, dtype="int64"))
    for name in ("day_of_week", "flight_number", "crs_dep_time", "crs_arr_time"):
        clean[name] = clean[name].astype("int64")
    return clean[list(CLEAN_COLUMNS)]


def make_raw(n: int = 12000, seed: int = SEED) -> pd.DataFrame:
    """BTS 原始列格式的合成数据，另含约 2% 取消和 0.4% 改航的航班。

    行顺序与 make_clean(n, seed) 相同，所以清洗后的 flight_id 可以和它对照。
    """
    clean = make_clean(n, seed)
    raw = clean.rename(columns={v: k for k, v in RAW_RENAME.items()})
    date = clean["flight_date"]
    raw["FlightDate"] = date.dt.strftime("%Y-%m-%d")
    raw["Year"], raw["Month"], raw["DayofMonth"] = date.dt.year, date.dt.month, date.dt.day

    dep_minutes = clean["crs_dep_time"] // 100 * 60 + clean["crs_dep_time"] % 100
    arr_minutes = clean["crs_arr_time"] // 100 * 60 + clean["crs_arr_time"] % 100
    raw["DepTime"] = _hhmm(dep_minutes + clean["dep_delay"]).astype("float64")
    raw["ArrTime"] = _hhmm(arr_minutes + clean["arr_delay"]).astype("float64")
    raw["DepDel15"] = (clean["dep_delay"] >= 15).astype("float64")
    raw["ArrDel15"] = (clean["arr_delay"] >= 15).astype("float64")
    raw["ActualElapsedTime"] = clean["crs_elapsed_time"] + clean["arr_delay"] - clean["dep_delay"]
    raw["Cancelled"], raw["Diverted"], raw["CancellationCode"] = 0.0, 0.0, None

    rng = np.random.default_rng(seed + 1)
    u = rng.random(n)
    cancelled, diverted = u < 0.02, (u >= 0.02) & (u < 0.024)
    arrival = ["ArrTime", "ArrDelay", "ArrDel15", "ActualElapsedTime", "AirTime"]
    arrival += [k for k, v in RAW_RENAME.items() if v in _CAUSES]
    raw.loc[cancelled | diverted, arrival] = np.nan
    raw.loc[cancelled, ["DepTime", "DepDelay", "DepDel15", "TaxiOut"]] = np.nan
    raw.loc[cancelled, "Cancelled"] = 1.0
    raw.loc[cancelled, "CancellationCode"] = rng.choice(["A", "B", "C"], int(cancelled.sum()))
    raw.loc[diverted, "Diverted"] = 1.0
    return raw[RAW_COLUMNS]


def make_features(n: int = 12000, seed: int = SEED) -> pd.DataFrame:
    """符合特征表契约的合成特征（与 features/ 的实现无关）。"""
    clean = make_clean(n, seed)
    features = clean[[*KEYS, TARGET]].copy()
    features["dep_hour"] = clean["crs_dep_time"] // 100
    features["day_of_week"] = clean["day_of_week"]
    features["distance"] = clean["distance"]
    features["carrier_index"] = clean["carrier"].map({c: i for i, c in enumerate(CARRIERS)})
    return features


def make_predictions(n: int = 12000, seed: int = SEED) -> pd.DataFrame:
    """符合预测表契约的合成预测：prior 只给平均延误率，signal 的概率与真实结果相关。"""
    clean = make_clean(n, seed)
    split = assign_split(clean["flight_date"])
    held_out = clean.loc[split != "train", ["flight_id", TARGET]].rename(columns={TARGET: "y_true"})
    held_out["split"] = split[split != "train"]
    rng = np.random.default_rng(seed + 2)
    prior = float(clean.loc[split == "train", TARGET].mean())
    signal = np.clip(prior + 0.35 * (held_out["y_true"] - prior) + rng.normal(0, 0.12, len(held_out)), 0, 1)
    parts = [held_out.assign(model="prior", y_prob=prior), held_out.assign(model="signal", y_prob=signal)]
    return pd.concat(parts, ignore_index=True)[PREDICTION_COLUMNS]
