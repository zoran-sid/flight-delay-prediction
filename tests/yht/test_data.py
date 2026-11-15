import zipfile

import pandas as pd
import pytest

from flightdelay.config import DATASET_END, DATASET_START, Workspace
from flightdelay.data.clean import ANOMALY_RULES, anomaly_flags, clean_flights
from flightdelay.data.dataset import is_sampled_day
from flightdelay.data.load import load_raw, read_bts_zip
from flightdelay.data.quality import (
    daily_coverage,
    label_check,
    missing_summary,
    monthly_summary,
    status_summary,
)
from flightdelay.schema import RAW_COLUMNS, ContractError, validate_clean


def test_clean_table_meets_contract(raw_small):
    validate_clean(clean_flights(raw_small))


def test_cancelled_and_diverted_flights_are_excluded(raw_small):
    clean = clean_flights(raw_small)
    unlabelled = (raw_small["Cancelled"] == 1) | (raw_small["Diverted"] == 1)
    assert unlabelled.any()
    assert len(clean) == int((~unlabelled).sum())
    assert not set(clean["flight_id"]) & set(raw_small.index[unlabelled])


def test_label_boundary_is_15_minutes(raw_small):
    raw = raw_small[raw_small["Cancelled"] == 0].head(3).copy()
    raw["Diverted"] = 0.0
    raw["ArrDelay"] = [14.0, 15.0, -3.0]
    assert clean_flights(raw)["is_delayed"].tolist() == [0, 1, 0]


def test_flight_id_is_row_position_in_raw(raw_small):
    clean = clean_flights(raw_small)
    carrier = raw_small["Reporting_Airline"].reset_index(drop=True)
    assert (carrier.loc[clean["flight_id"]].to_numpy() == clean["carrier"].to_numpy()).all()


def test_scheduled_departure_timestamp(raw_small):
    raw = raw_small[raw_small["Cancelled"] == 0].head(1).copy()
    raw["Diverted"] = 0.0
    raw["FlightDate"], raw["CRSDepTime"] = "2025-06-07", 905
    assert clean_flights(raw)["crs_dep_ts"].iloc[0] == pd.Timestamp("2025-06-07 09:05")


def test_missing_summary_counts(raw_small):
    table = missing_summary(raw_small).set_index("column")
    assert table.loc["Year", "missing"] == 0
    assert table.loc["ArrDelay", "missing"] == raw_small["ArrDelay"].isna().sum()
    assert table["missing_rate"].between(0, 1).all()


def test_status_summary_adds_up(raw_small):
    counts = status_summary(raw_small).set_index("item")["count"]
    assert counts["flights"] == len(raw_small)
    assert counts["labelled"] == counts["flights"] - counts["cancelled"] - counts["diverted"]


def test_monthly_summary_groups_by_month(raw_small):
    table = monthly_summary(raw_small)
    assert list(table.columns) == ["month", "flights", "cancelled", "cancel_rate", "delay_rate"]
    assert table["month"].is_monotonic_increasing
    assert table["flights"].sum() == len(raw_small)
    assert table["cancelled"].sum() == int((raw_small["Cancelled"].fillna(0) == 1).sum())
    assert table["cancel_rate"].between(0, 1).all()
    assert table["delay_rate"].dropna().between(0, 1).all()


def test_daily_coverage_has_one_row_per_date(raw_small):
    table = daily_coverage(raw_small)
    assert list(table.columns) == ["flight_date", "flights", "carriers", "cancelled", "cancel_rate"]
    assert len(table) == raw_small["FlightDate"].nunique()
    assert table["flight_date"].is_unique
    assert table["flight_date"].is_monotonic_increasing
    assert table["flights"].sum() == len(raw_small)
    assert table["cancelled"].sum() == int((raw_small["Cancelled"] == 1).sum())
    assert (table["carriers"] >= 1).all()
    assert (table["cancel_rate"] == table["cancelled"] / table["flights"]).all()


def test_label_check_matches_the_bts_flag(raw_small):
    counts = label_check(raw_small).set_index("item")["count"]
    kept = (raw_small["Cancelled"] == 0) & (raw_small["Diverted"] == 0)
    assert counts.sum() == int(kept.sum())
    assert counts["disagree"] == 0
    assert counts["unlabelled"] == int((kept & raw_small["ArrDelay"].isna()).sum())


def test_anomaly_flags_catch_one_problem_per_row(raw_small):
    base = raw_small[raw_small["Cancelled"] == 0].head(4).copy()
    base["Flight_Number_Reporting_Airline"] = [1.0, 2.0, 3.0, 4.0]
    base.set_index(pd.RangeIndex(4), inplace=True)
    base.loc[1, "CRSDepTime"] = 2460
    base.loc[2, "Distance"] = 0.0
    base.loc[3, "CRSElapsedTime"] = 0.0
    raw = pd.concat([base, base.iloc[[0]]], ignore_index=True)

    flags = anomaly_flags(raw)
    assert list(flags.columns) == ANOMALY_RULES
    assert not flags.loc[0].any()
    assert flags.loc[1, "bad_time"] and flags.loc[1].sum() == 1
    assert flags.loc[2, "bad_distance"] and flags.loc[2].sum() == 1
    assert flags.loc[3, "bad_duration"] and flags.loc[3].sum() == 1
    assert flags.loc[4, "duplicate"] and flags.loc[4].sum() == 1


def test_monthly_summary_gives_nan_delay_rate_without_labels(raw_small):
    raw = raw_small.copy()
    month = raw["FlightDate"].str[:7].max()
    rows = (raw["FlightDate"].str[:7] == month).to_numpy()
    raw.loc[rows, "Cancelled"] = 1.0
    raw.loc[rows, "ArrDelay"] = float("nan")

    table = monthly_summary(raw).set_index("month")
    assert table.loc[month, "cancel_rate"] == 1.0
    assert pd.isna(table.loc[month, "delay_rate"])


def _write_zip(path, frame, extra_files=()):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("On_Time_sample.csv", frame.to_csv(index=False))
        for name in extra_files:
            archive.writestr(name, "<html></html>")
    return path


def test_read_bts_zip_keeps_contract_columns_only(tmp_path, raw_small):
    frame = raw_small.head(20).assign(Div1Airport=None, Flights=1.0)
    raw = read_bts_zip(_write_zip(tmp_path / "month.zip", frame, extra_files=["readme.html"]))
    assert list(raw.columns) == RAW_COLUMNS
    assert len(raw) == 20
    assert raw["Reporting_Airline"].tolist() == frame["Reporting_Airline"].tolist()


def test_read_bts_zip_reports_missing_columns(tmp_path, raw_small):
    frame = raw_small.head(5).drop(columns=["ArrDelay"])
    with pytest.raises(ContractError, match="ArrDelay"):
        read_bts_zip(_write_zip(tmp_path / "month.zip", frame))


def test_is_sampled_day_keeps_every_fourth_day_from_the_start():
    dates = pd.Series(["2024-06-30", "2024-07-01", "2024-07-02", "2024-07-04", "2024-07-05", "2025-06-30"])
    assert is_sampled_day(dates).tolist() == [False, True, False, False, True, True]


def test_sampled_days_cover_every_weekday_and_month_evenly():
    days = pd.Series(pd.date_range(DATASET_START, DATASET_END))
    sampled = days[is_sampled_day(days)]
    assert len(sampled) == 92
    assert sampled.dt.day_of_week.value_counts().between(13, 14).all()
    assert sampled.dt.to_period("M").value_counts().between(7, 8).all()


def test_load_raw_reads_the_repository_dataset(tmp_path, raw_small):
    ws = Workspace("real", root=tmp_path)
    with pytest.raises(FileNotFoundError, match="flights.parquet"):
        load_raw(ws)
    ws.dataset_path.parent.mkdir(parents=True)
    raw_small.assign(extra=1).to_parquet(ws.dataset_path, index=False)
    loaded = load_raw(ws)
    assert list(loaded.columns) == RAW_COLUMNS
    assert len(loaded) == len(raw_small)


def test_load_raw_gives_synthetic_data_for_the_sample_workspace(ws):
    assert list(load_raw(ws).columns) == RAW_COLUMNS
