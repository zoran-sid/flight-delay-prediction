"""Availability metadata and counts for the round-2 retrospective context."""

from __future__ import annotations

import pandas as pd

from ..config import Workspace
from ..data.load import load_raw
from ..schema import feature_columns, validate_clean
from .build import build_features
from .catalog import CATALOG
from .context import observation_context


def feature_availability() -> pd.DataFrame:
    """One row per feature: data source, known event, clock, assumption and regression test."""
    rows = []
    for name, (group, outcomes, description) in CATALOG.items():
        event = "published schedule"
        assumption = "raw published schedule treated as available at T; no historical schedule snapshot"
        clock = "origin local schedule date"
        test = "test_context_ignores_target_label_columns_and_respects_shuffled_target_index"
        if group == "inbound":
            assumption += "; final tail assignment assumed known; same sampled date/component only"
            clock = "inferred common reference per date/component; not claimed UTC"
            event = "previous arrival/departure strictly before T; otherwise elapsed waiting time" if outcomes else "aircraft schedule"
            test = "test_predecessor_order_uses_common_clock_not_local_hhmm"
        elif group == "status":
            event = "departure strictly before T; scheduled backlog if no known departure"
            assumption += "; cancellation timestamps absent; same service-date history only"
            clock = "same origin local clock; window [T-180min,T)"
            test = "test_cancelled_schedule_remains_in_context_and_missing_departure_is_not_observed"
        elif group == "schedule":
            event = "same sampled-day schedules; no future-month frequency/imputation"
            test = "test_changes_to_june_schedules_cannot_change_may_features"
        elif group == "congestion":
            clock = "full scheduled local hour including arrival/departure rollover"
        rows.append({
            "feature": name, "group": group, "source": "raw schedule/event context", "available_event": event,
            "clock": clock, "assumption": assumption, "uses_outcomes": outcomes,
            "description": description, "test": test,
        })
    return pd.DataFrame(rows)


def context_audit(raw: pd.DataFrame, clean: pd.DataFrame, context: pd.DataFrame) -> pd.DataFrame:
    """Counts describe all fixed rows; they are never used to choose a model/feature set."""
    counts = {
        "raw_rows": len(raw), "target_rows": len(clean), "context_schedules": len(context),
        "context_rows_without_target": int((~context.flight_id.isin(clean.flight_id)).sum()),
        "context_missing_departure_event": int(context.act_dep_ts.isna().sum()),
        "context_missing_arrival_event": int(context.act_arr_ts.isna().sum()),
        "context_unknown_reference_clock": int(context._crs_dep_ref.isna().sum()),
        "context_non_hour_clock_shift": int((context.clock_shift_min.notna() & context.clock_shift_min.mod(60).ne(0)).sum()),
    }
    inferred = context._dest_offset - context._origin_offset
    expected = context.clock_shift_min.div(60).round().mul(60)
    counts["schedule_edges_disagree_with_reference_clock"] = int((inferred.notna() & inferred.ne(expected)).sum())
    counts["inconsistent_or_unknown_duration_inbound_donors_disabled"] = int((~context._clock_consistent).sum())
    before = build_features(clean)
    after = build_features(clean, context=context)
    for name in feature_columns(after):
        counts[f"changed_vs_legacy__{name}"] = int(before[name].sub(after[name]).abs().gt(1e-10).sum())
    return pd.DataFrame({"check": counts.keys(), "rows": counts.values()})


def run(ws: Workspace) -> None:
    raw = load_raw(ws)
    clean = validate_clean(pd.read_parquet(ws.clean_path))
    context = observation_context(raw)
    out = ws.report_dir("zc")
    feature_availability().to_csv(out / "feature_availability.csv", index=False)
    table = context_audit(raw, clean, context)
    table.to_csv(out / "context_audit.csv", index=False)
    print(table.head(9).to_string(index=False))
