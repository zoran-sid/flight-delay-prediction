"""合成样例：不依赖真实数据和他人代码，就能得到符合契约的各阶段表。

用途有两个：`python main.py all --sample` 几秒内跑通全流程；各模块的单元测试只用这里的表，
上游成员改代码不会让下游的测试失败。数值是随机生成的，**不能写进报告**。

维护：ZC。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import DELAY_THRESHOLD_MIN, SEED
from .evaluation.split import assign_split
from .schema import CLEAN_COLUMNS, KEYS, PREDICTION_COLUMNS, RAW_COLUMNS, RAW_RENAME, TARGET

CARRIERS = ("AA", "DL", "UA", "WN", "B6", "AS", "NK", "F9", "OO", "MQ")
AIRPORTS = {
    "ATL": "GA",
    "DFW": "TX",
    "DEN": "CO",
    "ORD": "IL",
    "LAX": "CA",
    "JFK": "NY",
    "SFO": "CA",
    "SEA": "WA",
    "MCO": "FL",
    "PHX": "AZ",
    "BOS": "MA",
    "EWR": "NJ",
}
BAD_WEATHER_DAYS = (13, 27)  # 一个落在训练期，一个落在测试期
_CAUSES = ["carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay"]


def _hhmm(minutes: np.ndarray) -> np.ndarray:
    minutes = np.mod(minutes, 1440).astype("int64")
    return minutes // 60 * 100 + minutes % 60


def make_clean(n: int = 6000, seed: int = SEED) -> pd.DataFrame:
    """符合清洗表契约的合成航班：延误概率随时刻、航司、机场和坏天气日变化。"""
    rng = np.random.default_rng(seed)
    codes = np.array(list(AIRPORTS))
    states = np.array(list(AIRPORTS.values()))
    k = len(codes)

    day = rng.integers(1, 31, n)
    carrier_i = rng.choice(len(CARRIERS), n, p=np.linspace(2.0, 1.0, len(CARRIERS)) / 15.0)
    origin_i = rng.integers(0, k, n)
    dest_i = (origin_i + rng.integers(1, k, n)) % k
    hour = rng.integers(5, 23, n)
    dep_minutes = hour * 60 + rng.choice(np.arange(0, 60, 5), n)

    route = rng.integers(200, 2600, (k, k))
    distance = ((route + route.T) // 2)[origin_i, dest_i].astype("float64")
    elapsed = np.round(distance / 8 + 40)

    carrier_effect = rng.normal(0, 0.35, len(CARRIERS))
    origin_effect = rng.normal(0, 0.30, k)
    logit = (
        -1.7
        + 0.09 * (hour - 12)
        + carrier_effect[carrier_i]
        + origin_effect[origin_i]
        + 1.2 * np.isin(day, BAD_WEATHER_DAYS)
    )
    late = rng.random(n) < 1 / (1 + np.exp(-logit))
    arr_delay = np.where(
        late,
        DELAY_THRESHOLD_MIN + np.round(rng.exponential(40, n)),
        np.minimum(np.round(rng.normal(-6, 8, n)), DELAY_THRESHOLD_MIN - 1),
    )
    dep_delay = np.round(arr_delay + rng.normal(3, 6, n))

    shares = rng.dirichlet([2.0, 0.3, 1.5, 0.05, 2.0], n)
    causes = np.floor(shares * arr_delay[:, None])
    causes[:, 0] += arr_delay - causes.sum(axis=1)
    causes[~late] = np.nan

    flight_date = pd.Timestamp("2025-06-01") + pd.to_timedelta(day - 1, unit="D")
    tail = np.array([f"N{100 + i % 40}{CARRIERS[c]}" for i, c in enumerate(carrier_i)], dtype=object)
    tail[rng.random(n) < 0.01] = None

    clean = pd.DataFrame(
        {
            "flight_date": flight_date,
            "day_of_week": flight_date.day_of_week.to_numpy() + 1,
            "carrier": np.array(CARRIERS)[carrier_i],
            "tail_number": tail,
            "flight_number": rng.integers(1, 3000, n),
            "origin": codes[origin_i],
            "origin_state": states[origin_i],
            "dest": codes[dest_i],
            "dest_state": states[dest_i],
            "crs_dep_time": _hhmm(dep_minutes),
            "crs_arr_time": _hhmm(dep_minutes + elapsed),
            "crs_dep_ts": flight_date + pd.to_timedelta(dep_minutes, unit="m"),
            "crs_elapsed_time": elapsed,
            "distance": distance,
            "dep_delay": dep_delay,
            "taxi_out": np.round(10 + rng.gamma(2.0, 4.0, n)),
            "arr_delay": arr_delay,
            "air_time": np.round(elapsed - 25 + rng.normal(0, 5, n)),
            **{name: causes[:, i] for i, name in enumerate(_CAUSES)},
            TARGET: late.astype("int64"),
        }
    )
    clean = clean.sort_values("crs_dep_ts", kind="stable").reset_index(drop=True)
    clean.insert(0, "flight_id", np.arange(n, dtype="int64"))
    for name in ("day_of_week", "flight_number", "crs_dep_time", "crs_arr_time"):
        clean[name] = clean[name].astype("int64")
    return clean[list(CLEAN_COLUMNS)]


def make_raw(n: int = 6000, seed: int = SEED) -> pd.DataFrame:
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
    raw["DepTime"] = _hhmm((dep_minutes + clean["dep_delay"]).to_numpy()).astype("float64")
    raw["ArrTime"] = _hhmm((arr_minutes + clean["arr_delay"]).to_numpy()).astype("float64")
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


def make_features(n: int = 6000, seed: int = SEED) -> pd.DataFrame:
    """符合特征表契约的合成特征（与 features/ 的实现无关）。"""
    clean = make_clean(n, seed)
    features = clean[[*KEYS, TARGET]].copy()
    features["dep_hour"] = clean["crs_dep_time"] // 100
    features["day_of_week"] = clean["day_of_week"]
    features["distance"] = clean["distance"]
    features["carrier_index"] = clean["carrier"].map({c: i for i, c in enumerate(CARRIERS)})
    return features


def make_predictions(n: int = 6000, seed: int = SEED) -> pd.DataFrame:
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
