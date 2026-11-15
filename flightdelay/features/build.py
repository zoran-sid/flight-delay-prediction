"""清洗表 → 特征表（契约见 docs/contracts.md 第 5 节）。维护：ZC。

特征按“组”组织：每组是一个函数，输入清洗表，返回与它行数、索引相同的数值表。
build_features 把各组横向拼起来；还没实现的组会被跳过，实现后自动加入，不需要改这里。
v0 的两组只用计划信息，不涉及任何航班的延误结果。待完成的 inbound、status 两组会用到
预测时点之前已经发生的起飞和到达，是效果提升的主要来源。
"""

from __future__ import annotations

import pandas as pd

from ..config import LEAD_MINUTES
from ..schema import KEYS, TARGET
from ..todo import attempt
from .congestion import congestion_features
from .inbound import inbound_features
from .status import airport_status_features


def time_features(clean: pd.DataFrame) -> pd.DataFrame:
    """计划起飞时刻与星期。"""
    hour = clean["crs_dep_time"] // 100 % 24
    return pd.DataFrame(
        {
            "dep_hour": hour,
            "dep_minute_of_day": hour * 60 + clean["crs_dep_time"] % 100,
            "day_of_week": clean["day_of_week"],
            "is_weekend": (clean["day_of_week"] >= 6).astype("int64"),
        },
        index=clean.index,
    )


def schedule_features(clean: pd.DataFrame) -> pd.DataFrame:
    """航线长度、计划时长，以及航司和机场在全部计划航班中的份额（规模）。"""
    block = pd.DataFrame(
        {
            "distance": clean["distance"],
            "crs_elapsed_time": clean["crs_elapsed_time"].fillna(clean["crs_elapsed_time"].median()),
        },
        index=clean.index,
    )
    for name in ("carrier", "origin", "dest"):
        block[f"{name}_share"] = clean[name].map(clean[name].value_counts(normalize=True)).astype("float64")
    return block


GROUPS = (time_features, schedule_features, congestion_features, inbound_features, airport_status_features)
# 这两组依赖预测时点，其余各组只用计划信息
TIMED_GROUPS = (inbound_features, airport_status_features)


def build_features(clean: pd.DataFrame, lead_minutes: int = LEAD_MINUTES, context: pd.DataFrame | None = None) -> pd.DataFrame:
    """每个航班一行：主键、标签和数值特征；行数与清洗表相同。

    lead_minutes 是预测时点距计划起飞的分钟数，正式流水线始终用默认值。
    第二轮正式入口提供 observation_context(raw)，避免事后清洗集合影响特征。
    不提供 context 时保留第一轮函数契约，用于既有验收与历史对照。
    """
    if context is not None:
        from .context import contextual_features

        return contextual_features(clean, context, lead_minutes)
    parts = [clean[[*KEYS, TARGET]]]
    for group in GROUPS:
        arguments = (clean, lead_minutes) if group in TIMED_GROUPS else (clean,)
        block = attempt(group, *arguments)
        if block is not None:
            parts.append(block)
    return pd.concat(parts, axis=1)
