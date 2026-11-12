import zipfile

import pandas as pd
import pytest

from flightdelay.data.clean import clean_flights
from flightdelay.data.load import read_bts_zip
from flightdelay.data.quality import missing_summary, status_summary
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
