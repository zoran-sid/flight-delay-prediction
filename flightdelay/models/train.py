"""训练模型并在验证集、测试集上给出延误概率。维护：LSY。"""

from __future__ import annotations

import pandas as pd

from ..evaluation.split import assign_split
from ..schema import PREDICTION_COLUMNS, TARGET, feature_columns
from ..todo import attempt, report
from .calibrate import calibrate
from .registry import CALIBRATED, build_models


def fit_predict(
    features: pd.DataFrame, models: dict | None = None, calibrated: tuple[str, ...] = CALIBRATED
) -> tuple[pd.DataFrame, dict]:
    """只用训练期的航班训练；返回（预测表，训练好的模型）。

    预测表每行是一个航班在一个模型下的延误概率，只包含验证期和测试期的航班。
    尚未实现的模型会被跳过。calibrated 中的模型另外生成一个在验证期校准的版本 "<名字>_cal"。
    """
    models = build_models() if models is None else models
    split = assign_split(features["flight_date"])
    columns = feature_columns(features)
    train, valid = features[split == "train"], features[split == "valid"]
    if train.empty:
        raise ValueError("训练期没有航班，请检查 config 中的切分日期")

    fitted = {}
    for name, model in models.items():
        try:
            model.fit(train[columns], train[TARGET])
        except NotImplementedError as error:
            report(error)
            continue
        fitted[name] = model
    for name in calibrated:
        if name in fitted and not valid.empty:
            model = attempt(calibrate, fitted[name], valid[columns], valid[TARGET])
            if model is not None:
                fitted[f"{name}_cal"] = model

    parts = []
    for name, model in fitted.items():
        for part in ("valid", "test"):
            rows = features[split == part]
            if rows.empty:
                continue
            parts.append(
                pd.DataFrame(
                    {
                        "flight_id": rows["flight_id"].to_numpy(),
                        "model": name,
                        "split": part,
                        "y_true": rows[TARGET].to_numpy(),
                        "y_prob": model.predict_proba(rows[columns])[:, 1],
                    }
                )
            )
    if not parts:
        return pd.DataFrame(columns=PREDICTION_COLUMNS), fitted
    return pd.concat(parts, ignore_index=True)[PREDICTION_COLUMNS], fitted
