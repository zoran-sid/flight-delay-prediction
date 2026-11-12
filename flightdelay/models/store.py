"""保存和读取训练好的模型（artifacts/<工作区>/models/<模型名>.joblib）。维护：LSY。"""

from __future__ import annotations

import joblib

from ..config import Workspace


def save_model(ws: Workspace, name: str, model) -> None:
    ws.models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, ws.models_dir / f"{name}.joblib")


def load_model(ws: Workspace, name: str):
    return joblib.load(ws.models_dir / f"{name}.joblib")


def list_models(ws: Workspace) -> list[str]:
    return sorted(path.stem for path in ws.models_dir.glob("*.joblib"))
