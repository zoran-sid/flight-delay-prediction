"""不靠机器学习的基线：任何模型都应该比它们好。维护：LSY。"""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin

from ..todo import pending


class PriorBaseline(ClassifierMixin, BaseEstimator):
    """对所有航班都预测训练集的平均延误率。"""

    def fit(self, X, y):
        self.classes_ = np.array([0, 1])
        self.prior_ = float(np.mean(y))
        return self

    def predict_proba(self, X):
        p = np.full(len(X), self.prior_)
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


class GroupRateBaseline(ClassifierMixin, BaseEstimator):
    """查表基线：预测“训练集中同一组航班的延误率”，例如按起飞小时分组。

    columns 是用来分组的特征列。fit(X, y) 时 X 是带列名的 DataFrame：
        prior_ = 训练集平均延误率
        每组的延误率 = (该组延误数 + prior_weight · prior_) / (该组航班数 + prior_weight)
    predict_proba(X) 返回形状 (行数, 2) 的数组，第二列是延误概率；训练集中没出现过的组用 prior_。
    fit 还要设置 classes_ = np.array([0, 1]) 并返回 self。
    """

    def __init__(self, columns=("dep_hour",), prior_weight: float = 20.0):
        self.columns = columns
        self.prior_weight = prior_weight

    def fit(self, X, y):
        y = np.asarray(y)
        if len(X) != len(y):
            raise ValueError("X 和 y 的行数必须一致")
        self.classes_ = np.array([0, 1])
        self.prior_ = float(np.mean(y))
        groups = X.loc[:, list(self.columns)].copy()
        groups["_target"] = y
        summary = groups.groupby(list(self.columns), dropna=False)["_target"].agg(["sum", "count"])
        denominator = summary["count"] + self.prior_weight
        self.rates_ = (
            (summary["sum"] + self.prior_weight * self.prior_) / denominator
        ).rename("rate")
        return self

    def predict_proba(self, X):
        groups = X.loc[:, list(self.columns)]
        rates = groups.merge(
            self.rates_.reset_index(),
            on=list(self.columns),
            how="left",
            sort=False,
        )["rate"].fillna(self.prior_)
        p = rates.to_numpy(dtype=float)
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)
