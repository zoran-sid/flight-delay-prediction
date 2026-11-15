"""概率校准：让“预测 30% 会延误”的航班里真的有大约 30% 延误。维护：LSY。"""

from __future__ import annotations

from sklearn.calibration import CalibratedClassifierCV

try:
    from sklearn.frozen import FrozenEstimator
except ImportError:  # scikit-learn 1.5 使用 prefit，保持 requirements.txt 声明的兼容范围。
    FrozenEstimator = None


def calibrate(model, X_valid, y_valid, method: str = "isotonic"):
    """用验证期数据校准一个已训练的模型，返回带 predict_proba 的新模型；不重新训练、不修改原模型。

    建议用 sklearn.calibration.CalibratedClassifierCV 包住 sklearn.frozen.FrozenEstimator(model)。
    method 为 "isotonic" 或 "sigmoid"。
    注意：校准用了验证期的标签，所以校准后模型在验证期的指标偏乐观，结论以测试期为准。
    """
    if method not in {"isotonic", "sigmoid"}:
        raise ValueError("method 必须是 isotonic 或 sigmoid")
    if FrozenEstimator is None:
        calibrated = CalibratedClassifierCV(model, method=method, cv="prefit")
    else:
        calibrated = CalibratedClassifierCV(FrozenEstimator(model), method=method)
    calibrated.fit(X_valid, y_valid)
    return calibrated
