"""把各阶段串起来。维护：ZC。

每个阶段的入口是对应成员包里的 run(ws)。成员给自己的阶段加产出时改自己的 run.py，不需要改这里。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from .config import Workspace
from .data.run import run as run_clean
from .eda.explain import run as run_explain
from .eda.run import run as run_eda
from .evaluation.run import run as run_evaluate
from .features.lead_curve import run as run_lead_curve
from .features.audit import run as run_feature_audit
from .features.ablation import run as run_ablation
from .features.run import run as run_features
from .models.run import run as run_train
from .models.tune import run as run_tune
from .schema import validate_clean, validate_features, validate_predictions


@dataclass(frozen=True)
class Stage:
    run: Callable[[Workspace], None]
    needs: tuple[str, ...] = ()
    output: Callable[[Workspace], object] | None = None  # 下游要读的文件
    in_all: bool = True  # 是否包含在 `python main.py all` 中


STAGES = {
    "clean": Stage(run_clean, (), lambda ws: ws.clean_path),
    "eda": Stage(run_eda, ("clean",)),
    "features": Stage(run_features, ("clean",), lambda ws: ws.features_path),
    "tune": Stage(run_tune, ("features",), in_all=False),
    "train": Stage(run_train, ("features",), lambda ws: ws.predictions_path),
    "evaluate": Stage(run_evaluate, ("train",), lambda ws: ws.metrics_path),
    "explain": Stage(run_explain, ("train",)),
    "leadcurve": Stage(run_lead_curve, ("clean",), in_all=False),
    "audit": Stage(run_feature_audit, ("clean",), in_all=False),
    "ablation": Stage(run_ablation, ("features",), in_all=False),
}


def run_stage(name: str, ws: Workspace) -> None:
    """运行一个阶段；它依赖的上游产物不存在时，先运行上游。"""
    stage = STAGES[name]
    for upstream in stage.needs:
        if not STAGES[upstream].output(ws).exists():
            run_stage(upstream, ws)
    stage.run(ws)


def run_all(ws: Workspace) -> None:
    """按顺序重跑全部阶段。"""
    for stage in STAGES.values():
        if stage.in_all:
            stage.run(ws)


def check(ws: Workspace) -> list[str]:
    """用契约校验已有的产物；不符合时抛出 ContractError。返回检查过的文件说明。"""
    checks = [
        ("清洗表", ws.clean_path, validate_clean),
        ("特征表", ws.features_path, validate_features),
        ("预测表", ws.predictions_path, validate_predictions),
    ]
    messages = []
    for label, path, validate in checks:
        if not path.exists():
            messages.append(f"{label}：尚未生成")
            continue
        table = validate(pd.read_parquet(path))
        messages.append(f"{label}：符合契约（{len(table):,} 行）")
    return messages
