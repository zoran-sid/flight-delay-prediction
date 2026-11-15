# 第一轮整合记录

日期：2026-11-15。整合目标：将成员已提交的实现合入 `develop`，验证接口、防泄漏和完整流水线，并统一生成真实数据结果。

## 合入范围

| 成员 | 来源 | 内容 |
| --- | --- | --- |
| GSB | `a5ec16f`、`61a6d5d`、`045646e`、`e257d4a`，本轮开始前已在 develop | Wilson 区间、每日延误率、关联强度、分布漂移及小结 |
| YHT | [PR #6](https://github.com/zoran-sid/flight-delay-prediction/pull/6) | 数据质量、异常规则、月度汇总、测试及数据说明 |
| LSY | [PR #8](https://github.com/zoran-sid/flight-delay-prediction/pull/8) | 规则基线、网格调参、概率校准及 LightGBM 参数 |
| TYX | [PR #9](https://github.com/zoran-sid/flight-delay-prediction/pull/9) | bootstrap 区间、代价阈值、分片评价及小结 |

成员 PR 均使用 merge commit 合并，保留原始提交。YHT 的 `docs/ai-usage.md` 与 develop 同时追加记录产生冲突，解决时保留了双方全部记录。

## 整合修复

LSY 的校准实现直接导入 `sklearn.frozen.FrozenEstimator`，在依赖允许的 scikit-learn 1.5.2 中会触发 `ModuleNotFoundError`，从而阻止流水线导入。现在新版本继续使用 `FrozenEstimator`，1.5 使用 `CalibratedClassifierCV(..., cv="prefit")`。两种路径均只在验证期拟合校准映射，保留原模型。

CI 增加 scikit-learn 1.5.2 的模型模块检查。依赖范围、数据文件、预测时点、特征接口和验收测试期望值保持原有契约。

## 验证结果

| 验证 | 结果 |
| --- | --- |
| `python -m pytest` | 116 passed，0 skipped，覆盖全流程与防泄漏测试 |
| `python -m pytest tests/lsy`，scikit-learn 1.5.2 | 15 项通过 |
| `python -m pytest tests/lsy`，scikit-learn 1.9.1 | 15 项通过 |
| `python main.py all --sample`、`python main.py check --sample` | 通过，仅用于开发验证 |
| `python main.py all`、`python main.py check` | 通过，真实结果写入 reports |
| `git diff --check` | 通过 |

真实数据运行环境：Python 3.12.15、NumPy 2.5.4、pandas 3.1.1、PyArrow 26.0.1、SciPy 1.18.1、scikit-learn 1.9.1、LightGBM 4.7.0、Matplotlib 3.11.2。兼容验证单独从临时目录加载 scikit-learn 1.5.2。

## 统一重跑结果

真实原始表 1,789,161 行，清洗后 1,758,020 行；20 个特征；4 个基础模型和 2 个校准版本，验证及测试预测合计 1,882,212 行。训练期 1,444,318 行，验证期 153,765 行，测试期 159,937 行。

数据质量核对：标签一致 1,758,020 行、不一致 0 行、缺失 0 行；四条异常规则均命中 0 行。新增每日覆盖、清洗日志、月度汇总及图表均由真实数据生成。

测试期结果如下，完整精度见 `reports/tyx/metrics.csv`：

| 模型 | PR-AUC | ROC-AUC | Accuracy（阈值 0.5） | Brier |
| --- | --- | --- | --- | --- |
| prior | 0.289 | 0.500 | 0.711 | 0.214 |
| hour_rate | 0.417 | 0.685 | 0.711 | 0.201 |
| logreg | 0.581 | 0.744 | 0.759 | 0.173 |
| lgbm | 0.704 | 0.803 | 0.800 | 0.146 |
| logreg_cal | 0.576 | 0.744 | 0.763 | 0.170 |
| lgbm_cal | 0.698 | 0.803 | 0.800 | 0.145 |

模型按验证期 PR-AUC 选择，排除使用验证标签拟合的校准版本。所选模型为 `lgbm`，验证期 PR-AUC 为 0.621。参数沿用 LSY 在验证期搜索得到的组合，本轮未依据测试结果调整模型、特征或阈值，也未重跑调参搜索。

漏报代价 5、误报代价 1 时，验证期选择阈值 0.14；测试期 recall 为 80.34%、precision 为 45.29%、accuracy 为 66.27%。LightGBM 的 95% 航班级 bootstrap PR-AUC 区间为 0.7005–0.7074。区间按航班重抽，未处理同日相关性；日期分片提供该月 8 个抽样日的波动信息。

真实结果由 `python main.py all` 统一生成，原有调参表保留为 LSY 的参数选择记录。`reports/zc/lead_time_curve.*` 来自此前的起始参数实验，本轮未重跑，应与当前调参后的主模型指标分开引用。

## 报告收尾事项

第一轮完成代码整合与可复现验证。最终报告编写前，各成员按本轮生成的表更新自己的小结：

- TYX：小结仍引用起始参数下的 0.701 / 0.801、旧置信区间和旧分片数字，需对齐当前 `metrics.csv`、`metrics_ci.csv` 及分片表。
- GSB：LightGBM 置换重要性需对齐新表；当前 `inbound_delay` 为 0.3092、`inbound_sched_gap` 为 0.2019。模型重要性支持对模型依赖的解释，天气和延误传播机制的归因需要额外证据。
- LSY：将“最终模型选择以测试期一次性评价为准”改为“模型选择依据验证期，测试期用于最终报告”，与代码和契约一致。
- YHT：高取消率日期的天气归因需事件证据，或保留对日期及取消率的描述。
- ZC：补全 `reports/zc/summary.md`；若更新提前量曲线，统一模型参数并说明实验条件。

本轮整合结果位于 develop；main 继续按项目安排保留为稳定提交分支。
