"""Label-independent schedule/event context for round-2 retrospective features.

The raw file has no historical schedule, tail-assignment or cancellation snapshots.
This removes completed-flight selection from donors, but cannot recreate those snapshots.
Old one-argument feature functions remain available for baseline/acceptance comparisons.
"""

from __future__ import annotations

from collections import defaultdict, deque

import numpy as np
import pandas as pd

from ..config import LEAD_MINUTES, STATUS_WINDOW_MINUTES
from ..data.clean import add_timestamps
from ..schema import KEYS, RAW_RENAME, TARGET
from .inbound import INBOUND_COLUMNS
from .status import STATUS_COLUMNS


def observation_context(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep valid published schedules regardless of eventual outcome/label availability.

    flight_id is the original row position. Only valid date/HHMM and airport codes
    and duplicate schedule keys determine membership; outcome labels never determine it.
    Missing events remain NaT and are never counted as observed departures/arrivals.
    """
    names = [
        "FlightDate", "Reporting_Airline", "Tail_Number", "Flight_Number_Reporting_Airline", "Origin", "Dest",
        "CRSDepTime", "CRSArrTime", "CRSElapsedTime", "Distance", "DepDelay", "ArrDelay",
    ]
    frame = raw[names].reset_index(drop=True).rename(columns=RAW_RENAME).copy()
    frame.insert(0, "flight_id", np.arange(len(frame), dtype="int64"))
    frame["flight_date"] = pd.to_datetime(frame["flight_date"], errors="coerce")
    valid = frame["flight_date"].notna() & frame[["origin", "dest"]].notna().all(axis=1)
    for name in ("crs_dep_time", "crs_arr_time", "crs_elapsed_time", "distance", "dep_delay", "arr_delay"):
        frame[name] = pd.to_numeric(frame[name], errors="coerce").replace([np.inf, -np.inf], np.nan)
    for name in ("crs_dep_time", "crs_arr_time"):
        value = frame[name]
        valid &= value.between(0, 2400) & (value % 100 < 60) & (value % 1 == 0)
    valid &= ~frame.duplicated(["flight_date", "carrier", "flight_number", "origin", "crs_dep_time"], keep="first")
    frame = frame.loc[valid].copy()
    frame["_duration_known"] = frame["crs_elapsed_time"].gt(0)
    frame.loc[~frame["_duration_known"], "crs_elapsed_time"] = np.nan
    frame = add_timestamps(frame)
    return reference_clock(frame).reset_index(drop=True)


def reference_clock(context: pd.DataFrame) -> pd.DataFrame:
    """Infer relative airport clocks per sampled day from schedule-only clock shifts.

    No UTC claim: each connected graph is anchored to ATL when present, otherwise
    a deterministic airport. A maximum-support spanning forest limits the influence
    of isolated inconsistent schedules. Components remain separate for ordering.
    Offsets are per date, not an exact within-day DST history; residuals are rounded
    for inference only. Conflicting donor schedules cannot supply an inbound state.
    """
    frame = context.copy()
    known = frame.loc[frame["_duration_known"] & frame["clock_shift_min"].abs().lt(720)].copy()
    known["shift"] = (known["clock_shift_min"] / 60).round() * 60
    edges = known.groupby(["flight_date", "origin", "dest", "shift"]).size().rename("n").reset_index()
    offsets, components = {}, {}
    for day, daily in edges.groupby("flight_date", sort=True):
        graph = defaultdict(list)
        parent = {}

        def root_of(airport):
            parent.setdefault(airport, airport)
            while parent[airport] != airport:
                parent[airport] = parent[parent[airport]]
                airport = parent[airport]
            return airport

        for row in daily.sort_values("n", ascending=False, kind="stable").itertuples():
            left, right = root_of(row.origin), root_of(row.dest)
            if left == right:
                continue
            parent[left] = right
            graph[row.origin].append((row.dest, float(row.shift)))
            graph[row.dest].append((row.origin, -float(row.shift)))
        roots = sorted(graph)
        if "ATL" in graph:
            roots.remove("ATL")
            roots.insert(0, "ATL")
        for root in roots:
            if (day, root) in offsets:
                continue
            offsets[day, root] = 0.0
            components[day, root] = root
            queue = deque([root])
            while queue:
                airport = queue.popleft()
                for dest, shift in graph[airport]:
                    if (day, dest) not in offsets:
                        offsets[day, dest] = offsets[day, airport] + shift
                        components[day, dest] = root
                        queue.append(dest)
    for airport in ("origin", "dest"):
        keys = pd.MultiIndex.from_frame(frame[["flight_date", airport]])
        frame[f"_{airport}_offset"] = pd.Series(offsets).reindex(keys).to_numpy()
    keys = pd.MultiIndex.from_frame(frame[["flight_date", "origin"]])
    frame["_component"] = pd.Series(components).reindex(keys).to_numpy()
    for kind in ("crs", "act"):
        frame[f"_{kind}_dep_ref"] = frame[f"{kind}_dep_ts"] - pd.to_timedelta(frame["_origin_offset"], unit="m")
        frame[f"_{kind}_arr_ref"] = frame[f"{kind}_arr_ts"] - pd.to_timedelta(frame["_dest_offset"], unit="m")
    inferred = frame["_dest_offset"] - frame["_origin_offset"]
    frame["_clock_consistent"] = frame["_duration_known"] & inferred.eq(frame["clock_shift_min"].div(60).round().mul(60))
    return frame


def context_inbound(context: pd.DataFrame, lead_minutes: int = LEAD_MINUTES) -> pd.DataFrame:
    """Same-date aircraft predecessor, sorted on a common inferred clock.

    Tail assignments remain a retrospective assumption. No link across missing
    sampled days or disconnected clock components; unknown clocks use no inbound.
    """
    out = pd.DataFrame(0.0, index=context.index, columns=INBOUND_COLUMNS)
    out[["leg_of_day", "tail_flights_that_day"]] = 1
    legs = context.loc[context["tail_number"].notna() & context["_crs_dep_ref"].notna()].sort_values(
        ["_crs_dep_ref", "flight_id"], kind="stable"
    )
    groups = legs.groupby(["tail_number", "flight_date", "_component"], sort=False)
    out.loc[legs.index, "leg_of_day"] = (groups.cumcount() + 1).to_numpy()
    out.loc[legs.index, "tail_flights_that_day"] = groups["flight_id"].transform("size").to_numpy()
    columns = ["dest", "_clock_consistent", "_crs_dep_ref", "_crs_arr_ref", "_act_dep_ref", "_act_arr_ref", "dep_delay", "arr_delay"]
    previous = groups[columns].shift()
    connects = previous["dest"].notna() & previous["dest"].eq(legs["origin"]) & previous["_clock_consistent"].eq(True)
    t = legs["_crs_dep_ref"] - pd.Timedelta(minutes=lead_minutes)
    arrived = connects & previous["_act_arr_ref"].lt(t) & previous["arr_delay"].notna()
    airborne = connects & ~arrived & previous["_act_dep_ref"].lt(t) & previous["dep_delay"].notna()
    waiting = connects & ~arrived & ~airborne
    late_so_far = (t - previous["_crs_dep_ref"]).dt.total_seconds().div(60).clip(lower=0)
    out.loc[legs.index, "inbound_state"] = np.select([arrived, airborne, waiting], [3, 2, 1], 0)
    out.loc[legs.index, "inbound_delay"] = np.select(
        [arrived, airborne, waiting], [previous["arr_delay"], previous["dep_delay"], late_so_far], 0.0
    )
    gap = (legs["_crs_dep_ref"] - previous["_crs_arr_ref"]).dt.total_seconds().div(60)
    out.loc[legs.index, "inbound_sched_gap"] = gap.where(connects, 0).fillna(0).to_numpy()
    return out.astype({name: "int64" for name in INBOUND_COLUMNS[:3]})


def context_status(context: pd.DataFrame, lead_minutes: int = LEAD_MINUTES) -> pd.DataFrame:
    """Local airport/date window; schedules include flights without final arrival labels.

    No known departure => not observed departed, even if eventually cancelled.
    Cancellation announcement times are unavailable, so backlog is a schedule proxy.
    """
    result = pd.DataFrame(0.0, index=context.index, columns=STATUS_COLUMNS)
    for _, rows in context.groupby(["origin", "flight_date"], sort=False):
        observed = rows.loc[rows["act_dep_ts"].notna() & rows["dep_delay"].notna()].sort_values("act_dep_ts")
        actual = observed["act_dep_ts"].to_numpy(dtype="datetime64[ns]").astype("int64")
        scheduled = rows["crs_dep_ts"].to_numpy(dtype="datetime64[ns]").astype("int64")
        t = scheduled - lead_minutes * 60_000_000_000
        departed = np.searchsorted(actual, t, side="left")
        left = np.searchsorted(actual, t - STATUS_WINDOW_MINUTES * 60_000_000_000, side="left")
        recent = departed - left
        delay = np.r_[0.0, observed["dep_delay"].clip(lower=0).cumsum()]
        late = np.r_[0.0, observed["dep_delay"].ge(15).cumsum()]
        backlog = np.searchsorted(np.sort(scheduled), t - 15 * 60_000_000_000, side="left") - departed
        result.loc[rows.index] = np.column_stack([
            recent, (delay[departed] - delay[left]) / np.maximum(recent, 1),
            (late[departed] - late[left]) / np.maximum(recent, 1), np.maximum(backlog, 0),
        ])
    return result.astype({name: "int64" for name in (STATUS_COLUMNS[0], STATUS_COLUMNS[3])})


def context_congestion(context: pd.DataFrame) -> pd.DataFrame:
    """Count schedules by airport and full local timestamp hour, including midnight rollover."""
    hours = context.assign(
        _dep_hour=context["crs_dep_ts"].dt.floor("h"), _arr_hour=context["crs_arr_ts"].dt.floor("h")
    )
    return pd.DataFrame({
        "origin_hour_flights": hours.groupby(["origin", "_dep_hour"])["flight_id"].transform("size"),
        "dest_hour_flights": hours.groupby(["dest", "_arr_hour"])["flight_id"].transform("size"),
    }, index=context.index).astype("int64")


def contextual_features(clean: pd.DataFrame, context: pd.DataFrame, lead_minutes: int = LEAD_MINUTES) -> pd.DataFrame:
    """Project full schedule-context features onto labelled targets by stable flight_id.

    Frequencies and duration fallback use this sampled day's published schedules,
    never future months or the final labelled cohort. Output remains the same 20 columns.
    """
    from .build import time_features

    if context["flight_id"].duplicated().any():
        raise ValueError("context flight_id must be unique")
    missing = set(clean["flight_id"]) - set(context["flight_id"])
    if missing:
        raise ValueError(f"target flights missing from schedule context: {sorted(missing)[:5]}")
    schedule = pd.DataFrame(index=context.index)
    schedule["distance"] = context["distance"].fillna(0)
    day_median = context.groupby("flight_date")["crs_elapsed_time"].transform("median")
    schedule["crs_elapsed_time"] = context["crs_elapsed_time"].fillna(day_median).fillna(0)
    size = context.groupby("flight_date")["flight_id"].transform("size")
    for name in ("carrier", "origin", "dest"):
        schedule[f"{name}_share"] = context.groupby(["flight_date", name], dropna=False)["flight_id"].transform("size") / size
    clock = context.assign(day_of_week=context["flight_date"].dt.day_of_week + 1)
    blocks = [time_features(clock), schedule, context_congestion(context), context_inbound(context, lead_minutes), context_status(context, lead_minutes)]
    all_features = pd.concat(blocks, axis=1)
    all_features.index = context["flight_id"].to_numpy()
    selected = all_features.loc[clean["flight_id"]].copy()
    selected.index = clean.index
    return pd.concat([clean[[*KEYS, TARGET]], selected], axis=1)
