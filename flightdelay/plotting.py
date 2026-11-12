"""全组统一的图表样式。图中文字用英文，避免不同电脑缺中文字体。

维护：ZC。
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

# 颜色含义全组一致：primary 表示主要对象，accent 表示对比或强调，muted 表示基线或参考
COLORS = {"primary": "#1f4e79", "accent": "#d9822b", "muted": "#8c8c8c"}

plt.rcParams.update(
    {
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.alpha": 0.25,
    }
)


def new_figure(width: float = 7.0, height: float = 4.0):
    """返回 (fig, ax)。"""
    return plt.subplots(figsize=(width, height))


def save_figure(fig, path: Path) -> Path:
    """保存并关闭图。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path
