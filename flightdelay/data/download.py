"""从 BTS 下载按月的原始压缩包。维护：YHT。"""

from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path

from ..config import URL_TEMPLATE


def month_url(month: str) -> str:
    """month 形如 "2025_6"（年_月，月份不补零）。"""
    return URL_TEMPLATE.format(month=month)


def zip_path(raw_dir: Path, month: str) -> Path:
    return Path(raw_dir) / f"ontime_{month}.zip"


def download_month(month: str, raw_dir: Path, force: bool = False) -> Path:
    """下载一个月的数据到 raw_dir；文件已存在时直接返回。"""
    target = zip_path(raw_dir, month)
    if target.exists() and not force:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    request = urllib.request.Request(month_url(month), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response, open(partial, "wb") as out:
        shutil.copyfileobj(response, out, length=1 << 20)
    partial.replace(target)
    return target
