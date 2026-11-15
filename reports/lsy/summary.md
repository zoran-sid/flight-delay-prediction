# LSY 小结：基线、模型、调参与校准

> 报告段落：§5 基线、模型与调参。数字只引用本目录下由真实数据生成的表和图。

## 我负责的部分

本模块比较从简单规则到非线性模型的四级方案，回答“在不使用测试期信息的前提下，哪种模型最适合预测到达延误概率”。训练期为 2024-07 至 2025-04，2025-05 用于调参和校准，2025-06 只用于最终报告。

## 可核验的产出

| 产出 | 文件或 PR |
| --- | --- |
| `GroupRateBaseline` | `flightdelay/models/baselines.py` |
| `tune` 与调参记录 | `flightdelay/models/tune.py`、`reports/lsy/tuning_*.csv` |
| `calibrate` | `flightdelay/models/calibrate.py` |
| LightGBM 搜索空间与参数选择 | `flightdelay/models/registry.py` |

## 主要发现

- 测试期延误率为 28.9%，`prior` 的 PR-AUC 为 0.289、ROC-AUC 为 0.500，是最低比较标准（`reports/tyx/metrics.csv`）。
- 不使用机器学习的 `hour_rate` 达到 PR-AUC 0.417、ROC-AUC 0.685；逻辑回归提升到 0.581/0.744；LightGBM 达到 0.704/0.803，说明非线性关系和特征交互带来主要增益。
- 网格搜索只在训练期拟合、验证期评分。逻辑回归最优 `C=10`，验证期 PR-AUC 为 0.490；LightGBM 最优为 `num_leaves=127`、`learning_rate=0.05`、`n_estimators=400`，验证期 PR-AUC 为 0.621（`tuning_logreg.csv`、`tuning_lgbm.csv`）。
- 验证期校准模型的 Brier score 略有改善，但测试期 `lgbm_cal` 的 PR-AUC 为 0.698，低于未校准 `lgbm` 的 0.704。因此校准主要用于概率解释，不应默认认为会提高排序指标。

## 限制与下一步

结果依赖当前 BTS 航班数据和起飞前 2 小时的信息集，不能直接代表其他机场、季节或外部天气条件。校准使用验证期标签，因此验证期指标偏乐观；最终模型选择以测试期一次性评价为准。后续可加入天气和更细的运营状态信息，但必须重新检查时间切分和数据泄漏。

## 报告段落草稿

我们设置了四级模型比较。`prior` 只输出训练期总体延误率，测试期 PR-AUC 为 0.289、ROC-AUC 为 0.500；按起飞小时统计历史延误率的 `hour_rate` 提升到 0.417/0.685，说明简单的时刻规律已经有预测价值。逻辑回归测试期达到 0.581/0.744，LightGBM 达到 0.704/0.803，在非线性关系和特征交互上进一步获益。调参严格只使用训练期和验证期：逻辑回归搜索 `C`，最优为 10；LightGBM 在 8 组参数中选择 `num_leaves=127`、`learning_rate=0.05`、`n_estimators=400`，验证期 PR-AUC 为 0.621，单组训练约 96 秒。校准版本使用验证期数据拟合概率映射，测试期 `lgbm_cal` 的 PR-AUC 为 0.698、Brier 为 0.145，未校准模型分别为 0.704 和 0.146，说明校准改善了概率解释但没有提高排序效果。最终结论以不泄漏的测试期结果为准。
