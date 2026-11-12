"""全组共享的配置：数据月份、标签阈值、时间切分、路径。

维护：ZC。这里的值是契约的一部分，改动走 contract PR（docs/contracts.md 第 9 节）。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 数据：BTS Reporting Carrier On-Time Performance，2024 年 7 月至 2025 年 6 月共 12 个月。
# 仓库里的 data/flights.parquet 是从这 12 个月中每 SAMPLE_EVERY_DAYS 天取 1 整天得到的（见 docs/data.md）。
MONTHS = (
    "2024_7", "2024_8", "2024_9", "2024_10", "2024_11", "2024_12",
    "2025_1", "2025_2", "2025_3", "2025_4", "2025_5", "2025_6",
)  # fmt: skip
URL_TEMPLATE = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{month}.zip"
)
DATASET_START = "2024-07-01"
DATASET_END = "2025-06-30"
SAMPLE_EVERY_DAYS = 4

# 标签：到达延误不少于 15 分钟记为延误（与 BTS 的准点定义一致）
DELAY_THRESHOLD_MIN = 15

# 预测时点：计划起飞前 LEAD_MINUTES 分钟。特征只能用这个时刻之前已经发生的事（docs/contracts.md 第 5 节）
LEAD_MINUTES = 120
# “机场近况”特征回看的时间窗，分钟
STATUS_WINDOW_MINUTES = 180

# 时间切分：训练 ≤ TRAIN_END < 验证 ≤ VALID_END < 测试
# 即训练 2024-07 至 2025-04，验证 2025-05，测试 2025-06
TRAIN_END = "2025-04-30"
VALID_END = "2025-05-31"

SEED = 6163
OWNERS = ("yht", "gsb", "tyx", "lsy", "zc")


@dataclass(frozen=True)
class Workspace:
    """一次运行读写文件的位置。

    real   真实数据：读取 data/flights.parquet，中间产物在 artifacts/real/，图表写入 reports/<缩写>/（提交到仓库）。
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
    def dataset_path(self) -> Path:
        return self.root / "data" / "flights.parquet"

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
