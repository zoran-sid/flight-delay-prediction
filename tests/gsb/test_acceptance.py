"""GSB 待完成函数的验收测试：函数未实现时显示为“跳过”，实现后自动生效。"""

import pandas as pd
import pytest

from flightdelay.eda.association import association_table, cramers_v
from flightdelay.eda.drift import period_shift, psi
from flightdelay.eda.patterns import add_interval, daily_delay_rate, delay_rate_by, with_dep_hour
from flightdelay.evaluation.split import assign_split
from flightdelay.schema import TARGET


def test_add_interval_known_value():
    table = pd.DataFrame({"carrier": ["AA"], "flights": [10], "delayed": [5], "delay_rate": [0.5]})
    result = add_interval(table)
    assert result["ci_low"].iloc[0] == pytest.approx(0.2366, abs=1e-4)
    assert result["ci_high"].iloc[0] == pytest.approx(0.7634, abs=1e-4)
    assert "ci_low" not in table.columns


def test_add_interval_contains_rate_and_narrows_with_more_flights(clean_small):
    result = add_interval(delay_rate_by(clean_small, "carrier"))
    assert (result["ci_low"] <= result["delay_rate"]).all() and (result["delay_rate"] <= result["ci_high"]).all()
    assert result["ci_low"].ge(0).all() and result["ci_high"].le(1).all()
    small = add_interval(pd.DataFrame({"flights": [20], "delayed": [4], "delay_rate": [0.2]}))
    large = add_interval(pd.DataFrame({"flights": [2000], "delayed": [400], "delay_rate": [0.2]}))
    width = lambda t: float(t["ci_high"].iloc[0] - t["ci_low"].iloc[0])
    assert width(large) < width(small)


def test_daily_delay_rate(clean_small):
    table = daily_delay_rate(clean_small)
    assert list(table.columns) == ["flight_date", "flights", "delayed", "delay_rate", "split"]
    assert len(table) == clean_small["flight_date"].nunique()
    assert table["flight_date"].is_monotonic_increasing
    assert table["flights"].sum() == len(clean_small)
    assert table["delayed"].sum() == clean_small[TARGET].sum()
    assert table["split"].tolist() == assign_split(table["flight_date"]).tolist()


def test_cramers_v_extremes():
    x = pd.Series(["a", "a", "b", "b"] * 5)
    assert cramers_v(x, x.map({"a": 0, "b": 1})) == pytest.approx(1.0)
    assert cramers_v(x, pd.Series([0, 1, 0, 1] * 5)) == pytest.approx(0.0)
    assert cramers_v(pd.Series(["a"] * 4), pd.Series([0, 1, 0, 1])) == 0.0


def test_cramers_v_known_value():
    # 列联表 [[30, 10], [10, 30]]：χ² = 20，n = 80，V = sqrt(20 / 80) = 0.5
    x = pd.Series(["a"] * 40 + ["b"] * 40)
    y = pd.Series([1] * 30 + [0] * 10 + [1] * 10 + [0] * 30)
    assert cramers_v(x, y) == pytest.approx(0.5)


def test_association_table(clean_small):
    clean = with_dep_hour(clean_small)
    columns = ["dep_hour", "carrier", "origin"]
    table = association_table(clean, columns)
    assert list(table.columns) == ["column", "levels", "cramers_v"]
    assert sorted(table["column"]) == sorted(columns)
    assert table["cramers_v"].is_monotonic_decreasing
    assert table["cramers_v"].between(0, 1).all()
    assert table.set_index("column").loc["carrier", "levels"] == clean["carrier"].nunique()


def test_psi_known_values():
    half = pd.Series(["a"] * 50 + ["b"] * 50)
    skewed = pd.Series(["a"] * 80 + ["b"] * 20)
    assert psi(half, half) == pytest.approx(0.0, abs=1e-12)
    assert psi(half, skewed) == pytest.approx(0.415888, abs=1e-5)
    assert psi(skewed, half) == pytest.approx(psi(half, skewed))


def test_psi_handles_category_missing_from_one_side():
    value = psi(pd.Series(["a"] * 100), pd.Series(["a"] * 50 + ["b"] * 50))
    assert value > 0.25 and value < float("inf")


def test_period_shift(clean_small):
    clean = with_dep_hour(clean_small)
    table = period_shift(clean, ["carrier", "dep_hour"])
    assert list(table.columns) == ["column", "psi"]
    assert sorted(table["column"]) == ["carrier", "dep_hour"]
    assert table["psi"].ge(0).all() and table["psi"].is_monotonic_decreasing

    split = assign_split(clean["flight_date"])
    shifted = clean.copy()
    shifted.loc[split == "test", "carrier"] = "ZZ"  # 测试期全部换成一个新航司
    result = period_shift(shifted, ["carrier", "dep_hour"])
    assert result["column"].iloc[0] == "carrier"
    assert result["psi"].iloc[0] > 1.0
