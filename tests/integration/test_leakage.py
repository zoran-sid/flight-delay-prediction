"""防泄漏的行为测试：把某个时刻之后才发生的起飞和到达改掉，预测时点不晚于该时刻的航班特征不应该变。

预测时点是计划起飞前 LEAD_MINUTES 分钟。一个航班的特征可以用计划信息，以及在它的预测时点之前
已经发生的起飞和到达；之后才发生的事，当时不可能知道（docs/contracts.md 第 5 节）。
各机场时钟不同，所以一次起飞要在出发地和到达地两个时钟上都晚于该时刻才会被改动。
"""

import pandas as pd
import pytest

from flightdelay.config import LEAD_MINUTES
from flightdelay.features.build import build_features
from flightdelay.schema import TARGET, feature_columns

DELAY_CAUSES = ["carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay"]


def later_events_changed(clean: pd.DataFrame, cut: pd.Timestamp) -> pd.DataFrame:
    """把 cut 之后才发生的起飞、到达都推迟 4 小时，相应的结果字段一起改。"""
    changed = clean.copy()
    extra = pd.Timedelta(minutes=240)
    on_dest_clock = changed["act_dep_ts"] + pd.to_timedelta(changed["clock_shift_min"], unit="m")
    departs_later = (changed["act_dep_ts"] >= cut) & (on_dest_clock >= cut)
    arrives_later = changed["act_arr_ts"] >= cut
    changed.loc[departs_later, ["dep_delay", "taxi_out"]] += 240
    changed.loc[departs_later, "act_dep_ts"] += extra
    changed.loc[arrives_later, ["arr_delay", "air_time"]] += 240
    changed.loc[arrives_later, "act_arr_ts"] += extra
    changed.loc[arrives_later, DELAY_CAUSES] = changed.loc[arrives_later, DELAY_CAUSES].fillna(0) + 48
    changed.loc[arrives_later, TARGET] = 1
    return changed


@pytest.mark.parametrize("cut", ["2024-10-21 12:00", "2025-05-09 08:00", "2025-06-14 17:00"])
def test_features_use_only_what_had_happened_by_prediction_time(clean_small, cut):
    cut = pd.Timestamp(cut)
    changed = later_events_changed(clean_small, cut)
    assert not changed["arr_delay"].equals(clean_small["arr_delay"])

    before, after = build_features(clean_small), build_features(changed)
    columns = feature_columns(before)
    predicted_by_cut = clean_small["crs_dep_ts"] - pd.Timedelta(minutes=LEAD_MINUTES) <= cut
    assert predicted_by_cut.any() and not predicted_by_cut.all()
    pd.testing.assert_frame_equal(before.loc[predicted_by_cut, columns], after.loc[predicted_by_cut, columns])
