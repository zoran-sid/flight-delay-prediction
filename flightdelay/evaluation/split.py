"""时间切分：用较早的航班训练，用较晚的航班验证和测试，模拟预测未来航班。

维护：TYX。特征和模型阶段都通过这里取得切分，不各自实现。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import TRAIN_END, VALID_END


def assign_split(
    flight_date: pd.Series, train_end: str = TRAIN_END, valid_end: str = VALID_END
) -> pd.Series:
    """按航班日期返回 "train" / "valid" / "test"，索引与输入一致。"""
    train_end_ts, valid_end_ts = pd.Timestamp(train_end), pd.Timestamp(valid_end)
    if train_end_ts >= valid_end_ts:
        raise ValueError("train_end 必须早于 valid_end")
    dates = pd.to_datetime(flight_date)
    labels = np.select(
        [dates <= train_end_ts, dates <= valid_end_ts], ["train", "valid"], default="test"
    )
    return pd.Series(labels, index=flight_date.index, name="split")
