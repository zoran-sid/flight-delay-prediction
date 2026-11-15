"""参与比较的模型、调参的搜索空间、需要校准的模型。维护：LSY。

模型方案（由简单到复杂，每一级都要说明比上一级好多少）：
    prior      基准：不看任何特征，只预测训练集的平均延误率（相当于 DummyClassifier(strategy="prior")）
    hour_rate  规则基线：按起飞小时查历史延误率，不用机器学习
    logreg     逻辑回归：可解释的线性模型
    lgbm       LightGBM：主力模型，能学到非线性关系和特征之间的交互

新增模型只需在 build_models 里加一项：任何有 fit 和 predict_proba 的 scikit-learn 风格估计器都可以。
"""

from __future__ import annotations

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..config import SEED
from .baselines import GroupRateBaseline, PriorBaseline

# LightGBM 的起始参数。待完成（LSY）：用 `python main.py tune` 在验证期选出更好的值后改这里，
# 并在 reports/lsy/summary.md 写明搜索空间、选择理由和训练耗时。
LGBM_PARAMS = {"n_estimators": 400, "learning_rate": 0.05, "num_leaves": 127}


def make_logreg(C: float = 1.0):
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=1000, random_state=SEED))


def make_lgbm(**params):
    """LightGBM 分类器。固定随机种子并要求确定性结果，保证重跑得到相同的数字。"""
    from lightgbm import LGBMClassifier  # 用到时才导入：LightGBM 没装好时其余模型照常运行

    settings = {**LGBM_PARAMS, **params}
    return LGBMClassifier(**settings, random_state=SEED, deterministic=True, force_row_wise=True, verbose=-1)


def build_models() -> dict:
    """模型名 → 未训练的估计器。名字会出现在预测表、指标表和保存的模型文件名中。"""
    models = {
        "prior": PriorBaseline(),
        "hour_rate": GroupRateBaseline(columns=("dep_hour",)),
        "logreg": make_logreg(),
    }
    try:
        models["lgbm"] = make_lgbm()
    except (ImportError, OSError) as error:
        print(f"  - 未能加载 LightGBM，已跳过 lgbm（macOS 需先运行 brew install libomp）：{error}")
    return models


# 调参：模型名 → (构造函数, 参数网格)。`python main.py tune` 逐个搜索并写入 reports/lsy/tuning_<名字>.csv
SEARCH_SPACES = {
    "logreg": (make_logreg, {"C": [0.01, 0.1, 1.0, 10.0]}),
    "lgbm": (make_lgbm, {"num_leaves": [31, 127], "learning_rate": [0.05, 0.1], "n_estimators": [200, 400]}),
}

# 这些模型训练后会再生成一个概率校准版本，名字加后缀 _cal（calibrate 实现后生效）
CALIBRATED = ("logreg", "lgbm")
