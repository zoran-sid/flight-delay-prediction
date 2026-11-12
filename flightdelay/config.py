"""全组共享的配置：数据月份、标签阈值、时间切分、路径。

维护：ZC。这里的值是契约的一部分，改动走 contract PR（docs/contracts.md 第 9 节）。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 数据：BTS Reporting Carrier On-Time Performance，按月一个压缩包
MONTHS = ("2025_6",)
URL_TEMPLATE = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{month}.zip"
)

# 标签：到达延误不少于 15 分钟记为延误（与 BTS 的准点定义一致）
DELAY_THRESHOLD_MIN = 15

# 时间切分：训练 ≤ TRAIN_END < 验证 ≤ VALID_END < 测试
TRAIN_END = "2025-06-20"
VALID_END = "2025-06-25"

SEED = 6163
OWNERS = ("yht", "gsb", "tyx", "lsy", "zc")


@dataclass(frozen=True)
class Workspace:
    """一次运行读写文件的位置。

    real   真实数据：中间产物在 artifacts/real/，图表写入 reports/<缩写>/（提交到仓库）。
    sample 合成样例：全部写入 artifacts/sample/，不会覆盖真实结果。
    """

    name: str = "real"
    root: Path = ROOT

    @property
    def is_sample(self) -> bool:
        return self.name == "sample"

    @property
    def raw_dir(self) -> Path:
        return self.root / "data" / "raw"

    @property
    def artifacts(self) -> Path:
        return self.root / "artifacts" / self.name

    @property
    def clean_path(self) -> Path:
        return self.artifacts / "clean.parquet"

    @property
    def features_path(self) -> Path:
        return self.artifacts / "features.parquet"

    @property
    def predictions_path(self) -> Path:
        return self.artifacts / "predictions.parquet"

    @property
    def metrics_path(self) -> Path:
        return self.artifacts / "metrics.csv"

    @property
    def models_dir(self) -> Path:
        return self.artifacts / "models"

    def report_dir(self, owner: str) -> Path:
        """成员的图表目录；不存在时创建。"""
        if owner not in OWNERS:
            raise ValueError(f"未知成员缩写：{owner}")
        base = self.artifacts / "reports" if self.is_sample else self.root / "reports"
        path = base / owner
        path.mkdir(parents=True, exist_ok=True)
        return path
