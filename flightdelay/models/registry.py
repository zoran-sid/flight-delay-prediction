"""参与比较的模型、调参的搜索空间、需要校准的模型。维护：LSY。

新增模型只需在 build_models 里加一项：任何有 fit 和 predict_proba 的 scikit-learn 估计器都可以。
"""

from __future__ import annotations

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..config import SEED
from .baselines import GroupRateBaseline, PriorBaseline


def make_logreg(C: float = 1.0):
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=1000, random_state=SEED))


def build_models() -> dict:
    """模型名 → 未训练的估计器。名字会出现在预测表、指标表和保存的模型文件名中。

    待完成（LSY）：加入一个树模型（建议 HistGradientBoostingClassifier，名字用 "hgb"），
    参数取 `python main.py tune` 在验证集上选出的值，并在 reports/lsy/summary.md 写明选择理由。
    """
    return {
        "prior": PriorBaseline(),
        "hour_rate": GroupRateBaseline(columns=("dep_hour",)),
        "logreg": make_logreg(),
    }


# 调参：模型名 → (构造函数, 参数网格)。`python main.py tune` 逐个搜索并写入 reports/lsy/tuning_<名字>.csv
SEARCH_SPACES = {
    "logreg": (make_logreg, {"C": [0.01, 0.1, 1.0, 10.0]}),
}

# 这些模型训练后会再生成一个概率校准版本，名字加后缀 _cal（calibrate 实现后生效）
CALIBRATED = ("logreg",)
