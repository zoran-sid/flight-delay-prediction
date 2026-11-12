"""TYX 待完成函数的验收测试：函数未实现时显示为“跳过”，实现后自动生效。"""

import pandas as pd
import pytest

from flightdelay.features.build import build_features
from flightdelay.features.catalog import CATALOG, feature_catalog
from flightdelay.features.congestion import congestion_features
from flightdelay.features.history import history_features
from flightdelay.features.rotation import rotation_features
from flightdelay.schema import TARGET, feature_columns, validate_features


def _flights(clean_small, **columns):
    """取若干行清洗表并覆盖指定列；索引故意不从 0 开始，检查返回的索引是否对齐。"""
    n = len(next(iter(columns.values())))
    clean = clean_small.head(n).copy()
    clean.index = range(100, 100 + n)
    for name, values in columns.items():
        clean[name] = values
    if "flight_date" in columns:
        clean["flight_date"] = pd.to_datetime(clean["flight_date"])
    return clean


def test_feature_catalog_describes_every_feature(clean_small):
    features = build_features(clean_small)
    table = feature_catalog(features)
    assert table["feature"].tolist() == feature_columns(features)
    assert table["description"].str.len().gt(0).all()
    assert all(table.loc[table["feature"].str.endswith("_hist_rate"), "uses_outcomes"])


def test_feature_catalog_rejects_undocumented_feature(features_small):
    with pytest.raises(KeyError, match="mystery"):
        feature_catalog(features_small[["flight_id", "flight_date", TARGET]].assign(mystery=1.0))


def test_congestion_exact_values(clean_small):
    clean = _flights(
        clean_small,
        flight_date=["2025-06-01"] * 4 + ["2025-06-02"],
        origin=["ATL", "ATL", "ATL", "DEN", "ATL"],
        dest=["JFK", "JFK", "LAX", "JFK", "JFK"],
        crs_dep_time=[900, 959, 1000, 905, 930],
        crs_arr_time=[1130, 1200, 1130, 1159, 1130],
    )
    block = congestion_features(clean)
    assert block.index.equals(clean.index)
    assert list(block.columns) == ["origin_hour_flights", "dest_hour_flights"]
    assert block["origin_hour_flights"].tolist() == [2, 2, 1, 1, 1]
    assert block["dest_hour_flights"].tolist() == [2, 1, 1, 2, 1]


def test_congestion_treats_2400_as_midnight(clean_small):
    clean = _flights(
        clean_small,
        flight_date=["2025-06-01"] * 2,
        origin=["ATL", "ATL"],
        dest=["JFK", "JFK"],
        crs_dep_time=[2400, 15],
        crs_arr_time=[300, 345],
    )
    assert congestion_features(clean)["origin_hour_flights"].tolist() == [2, 2]


def test_history_exact_values(clean_small):
    clean = _flights(
        clean_small,
        flight_date=["2025-06-01"] * 4 + ["2025-06-02"] * 3,
        carrier=["AA", "AA", "DL", "DL", "AA", "DL", "UA"],
        origin=["ATL"] * 7,
        dest=["JFK"] * 7,
        **{TARGET: [1, 1, 0, 0, 0, 1, 1]},
    )
    block = history_features(clean, prior_weight=2.0, default_rate=0.2)
    assert block.index.equals(clean.index)
    assert list(block.columns) == ["carrier_hist_rate", "origin_hist_rate", "dest_hist_rate"]
    # 第一天没有历史；第二天：更早航班的总体延误率 g = 2/4，AA 为 (2 + 2·0.5)/(2 + 2)，DL 为 (0 + 1)/4，新航司 UA 得到 g
    assert block["carrier_hist_rate"].tolist() == pytest.approx([0.2] * 4 + [0.75, 0.25, 0.5])
    assert block["origin_hist_rate"].tolist() == pytest.approx([0.2] * 4 + [0.5] * 3)


def test_history_ignores_same_day_and_future_outcomes(clean_small):
    changed = clean_small.copy()
    later = changed["flight_date"] >= "2025-06-12"
    changed.loc[later, TARGET] = 1 - changed.loc[later, TARGET]
    before, after = history_features(clean_small), history_features(changed)
    unaffected = clean_small["flight_date"] <= "2025-06-12"
    pd.testing.assert_frame_equal(before[unaffected], after[unaffected])
    assert not before[~unaffected].equals(after[~unaffected])


def test_history_values_are_rates(clean_small):
    block = history_features(clean_small)
    assert block.notna().all().all()
    assert ((block >= 0) & (block <= 1)).all().all()


def test_rotation_exact_values(clean_small):
    clean = _flights(
        clean_small,
        flight_date=["2025-06-01"] * 4 + ["2025-06-02"],
        tail_number=["N1", "N1", "N2", None, "N1"],
        crs_dep_ts=pd.to_datetime(
            ["2025-06-01 15:00", "2025-06-01 08:00", "2025-06-01 09:00", "2025-06-01 10:00", "2025-06-02 07:00"]
        ),
    )
    block = rotation_features(clean)
    assert block.index.equals(clean.index)
    assert list(block.columns) == ["leg_of_day", "tail_flights_that_day"]
    assert block["leg_of_day"].tolist() == [2, 1, 1, 1, 1]
    assert block["tail_flights_that_day"].tolist() == [2, 2, 1, 1, 1]


def test_all_groups_together_meet_the_contract(clean_small):
    for group in (congestion_features, history_features, rotation_features):
        group(clean_small.head(50))  # 任何一组未实现时，本测试显示为跳过
    features = validate_features(build_features(clean_small))
    assert set(feature_columns(features)) == set(CATALOG)
