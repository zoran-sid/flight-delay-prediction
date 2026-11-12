"""防泄漏的行为测试：改掉某天及之后所有航班的结果，这一天及之前的特征不应该变。

预测时点是航班当天之前，所以一个航班的特征只能依赖严格早于当天的结果（docs/contracts.md 第 5 节）。
"""

import pandas as pd
import pytest

from flightdelay.features.build import build_features
from flightdelay.schema import OUTCOME_COLUMNS, TARGET, feature_columns


@pytest.mark.parametrize("cut", ["2025-06-10", "2025-06-21", "2025-06-26"])
def test_features_do_not_depend_on_same_day_or_future_outcomes(clean_small, cut):
    cut = pd.Timestamp(cut)
    changed = clean_small.copy()
    later = changed["flight_date"] >= cut
    changed.loc[later, TARGET] = 1 - changed.loc[later, TARGET]
    for name in OUTCOME_COLUMNS:
        changed.loc[later, name] = changed.loc[later, name].fillna(0) + 240

    before, after = build_features(clean_small), build_features(changed)
    columns = feature_columns(before)
    unaffected = before["flight_date"] <= cut
    pd.testing.assert_frame_equal(before.loc[unaffected, columns], after.loc[unaffected, columns])
