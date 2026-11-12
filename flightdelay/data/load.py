"""读取原始数据为 DataFrame（列为 schema.RAW_COLUMNS）。维护：YHT。"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd

from ..config import Workspace
from ..sample import make_raw
from ..schema import RAW_COLUMNS, RAW_TEXT_COLUMNS, ContractError


def read_bts_zip(path: Path) -> pd.DataFrame:
    """读取一个 BTS 压缩包里的 CSV，只保留契约中的原始列。"""
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise ContractError(f"{path.name} 中应有且只有一个 CSV，实际为 {names}")
        with archive.open(names[0]) as handle:
            header = pd.read_csv(handle, nrows=0).columns
        missing = [c for c in RAW_COLUMNS if c not in header]
        if missing:
            raise ContractError(f"{path.name} 缺少列：{', '.join(missing)}")
        with archive.open(names[0]) as handle:
            raw = pd.read_csv(
                handle,
                usecols=RAW_COLUMNS,
                dtype={name: "str" for name in RAW_TEXT_COLUMNS},
                low_memory=False,
            )
    return raw[RAW_COLUMNS]


def load_raw(ws: Workspace) -> pd.DataFrame:
    """样例工作区返回合成数据；真实工作区读取仓库里的 data/flights.parquet。"""
    if ws.is_sample:
        return make_raw()
    if not ws.dataset_path.exists():
        raise FileNotFoundError(
            f"找不到 {ws.dataset_path}。它应该随仓库一起下载；也可以运行 `python main.py dataset` 重建，"
            "或加 --sample 使用合成样例。"
        )
    return pd.read_parquet(ws.dataset_path)[RAW_COLUMNS]
