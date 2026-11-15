# TYX 小结：实验设计、评价与错误分析

> 报告段落：§1 问题与目标；§6 评价设计与结果。数字只引用本目录下由真实数据生成的表和图。

## 我负责的部分

我负责对模型输出做时间切分下的评价：比较 PR-AUC 等整体指标，量化抽样不确定性，按漏报和误报代价选阈值，并检查不同航司、机场和日期的表现。模型只用 2024 年 7 月至 2025 年 4 月训练，2025 年 5 月验证，2025 年 6 月测试；测试期不用于模型或阈值选择。

## 可核验的产出

| 产出 | 文件或 PR |
| --- | --- |
| `bootstrap_ci`、`bootstrap_table` | `flightdelay/evaluation/uncertainty.py`；`metrics_ci.csv` |
| `expected_cost`、`choose_threshold` | `flightdelay/evaluation/threshold.py`；`metrics_at_threshold.csv` |
| `slice_metrics` | `flightdelay/evaluation/errors.py`；`slices_by_carrier.csv`、`slices_by_origin.csv`、`slices_by_flight_date.csv` |
| 真实总体指标和模型对比图 | `metrics.csv`、`pr_auc_by_model.png` |

以上 CSV 均由真实数据运行 `python main.py evaluate` 生成。

## 主要发现

- 测试期共有 159,937 个航班，实际延误率为 28.9%；因此 PR-AUC 的随机排序基准约为 0.289（`metrics.csv`）。
- LightGBM 的测试期 PR-AUC / ROC-AUC 为 0.701 / 0.801；逻辑回归为 0.581 / 0.744，简单 prior 基线为 0.289 / 0.500（`metrics.csv`、`pr_auc_by_model.png`）。这说明排序能力较基线有明显提升，但不能解释为因果效果。
- 在 PR-AUC 的 bootstrap 区间中，LightGBM 为 0.698–0.705，逻辑回归为 0.577–0.587，prior 为 0.287–0.291（`metrics_ci.csv`）。LightGBM 与逻辑回归区间没有重叠；但该区间按航班重抽，不代表按日期聚类后的不确定性。
- 默认漏报代价 5、误报代价 1 时，LightGBM 在验证期选出的阈值为 0.14。测试期 recall 为 80.3%、precision 为 45.1%、accuracy 为 66.1%（`metrics_at_threshold.csv`）；相比阈值 0.5 的 39.9% recall 和 80.0% accuracy，模型以更多提醒换取了更少漏报。
- 日期分片的延误率从 2025-06-02 的 19.0% 到 2025-06-26 的 35.0%，recall 从 65.5% 到 86.4%（`slices_by_flight_date.csv`）。机场分片也有差异，例如 LGA 延误率 45.1%、recall 77.0%，HNL 延误率 11.7%、recall 55.8%（`slices_by_origin.csv`）；分组差异是描述性结果，不证明机场导致延误。

## 限制与下一步

测试结果只代表 2025 年 6 月这一个时间段。航班级 bootstrap 没有考虑同一天航班受共同天气影响，置信区间可能偏窄；日期分片展示的波动也只覆盖该月抽样到的 8 天。错误代价比例是业务假设，尚未用真实运营成本校准。分片差异不能作因果解释；后续可按日聚类估计不确定性，并结合实际提醒和改签成本重新评估阈值。

## 报告段落草稿

**§1 问题与目标。** 本项目要回答：在航班计划起飞前 2 小时，能否利用计划信息和预测时点前已发生的航班状态，识别到达延误至少 15 分钟的航班。2 小时是准确度与处置时间之间的折中。我们按日期训练、验证、测试，避免随机切分让相邻时间段的信息泄漏到测试评估中；测试期只用于一次最终报告。模型输出概率，既可用于排序，也可结合业务错误代价转成提醒决策。

**§6 评价设计与结果。** 测试集为 2025 年 6 月的 159,937 个航班，延误率 28.9%，PR-AUC 随机基准约为 0.289。LightGBM 的 PR-AUC / ROC-AUC 为 0.701 / 0.801（95% 航班级 bootstrap 区间：PR-AUC 0.698–0.705），高于逻辑回归的 0.581 / 0.744 和 prior 基线的 0.289 / 0.500。将漏报代价设为误报的 5 倍后，验证期选择的 LightGBM 阈值为 0.14；在测试期 recall 为 80.3%、precision 为 45.1%、accuracy 为 66.1%。这比阈值 0.5 时 39.9% recall、80.0% accuracy 更积极地提醒，体现了漏报与误报的取舍；代价比例仍是待运营数据验证的假设。日期分片中延误率为 19.0%–35.0%、recall 为 65.5%–86.4%，显示单月内也有明显波动。bootstrap 按航班重抽，未处理同日相关性；分片结果只描述差异，不作因果解释。
