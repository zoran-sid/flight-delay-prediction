# 第二轮公开项目对照记录

核验日期：2026-11-15；核验人：GSB（`gghhcf`）。第三轮复核：2026-11-17，只更新本组当前分数口径，外部数字与许可结论不变。方法：只读 README、许可证声明与关键代码文件，**不下载原始数据、不运行外部项目**。
表中的指标全部是**作者报告值**，本轮没有复现；`blob SHA` 固定本次查阅的 README 内容。

## 1 设定对照

| 来源 | 预测对象 | 预测时点与信息集 | 时间切分 | 测试期正类率 | 指标（作者报告） | 许可 |
| --- | --- | --- | --- | --- | --- | --- |
| [sabarishknight/regime-aware-flight-delay-prediction](https://github.com/sabarishknight/regime-aware-flight-delay-prediction) | 起飞延误 ≥15 分钟**或取消** | t\* = 计划起飞 −2h；I1 时刻表 → I5 含实时机场/来程状态 | 训练 2022-01–2024-06（400 万班），验证一年，测试 2025-07–2026-05（7,112,523 班） | README 未给；开发期自述 22% 航班被扰动 | LightGBM·I4 PR-AUC 0.748、ROC-AUC 0.855、Brier Skill 38.1% | **无**（API `license: null`，无 LICENSE 文件） |
| [nguyenhuynh110907-ops/bts-flight-delay-prediction](https://github.com/nguyenhuynh110907-ops/bts-flight-delay-prediction) | 到达延误 ≥15 分钟（`ArrDel15`），剔除取消/改航 | 计划信息（航司、机场、计划时刻、时长、距离），无实时状态 | 训练 2025-01–03、验证 04、测试 05；每月最多抽样 10 万班（seed 42） | **0.2345** | 逻辑回归 PR-AUC 0.329 / ROC 0.637；LightGBM 0.324 / 0.641；Brier 0.173 | **MIT** |
| [sharonteo/ai-flight-delay-prediction](https://github.com/sharonteo/ai-flight-delay-prediction) | 到达延误 ≥15 分钟（`ARR_DEL15`），剔除取消/改航 | 计划信息（航司、机场、时刻、时长、距离） | 训练 2026-06-01–23、测试 2026-06-24–30（月内按日期前向切分） | **0.222**（Dummy `prior` 的 PR-AUC 即正类率） | 随机森林 PR-AUC 0.410、ROC 0.710、precision 32.5%、recall 74.3% | **无**（API `license: null`，无 LICENSE 文件） |

## 2 逐项核验证据

### 2.1 sabarishknight/regime-aware-flight-delay-prediction

- README blob `f0d0f5f91fc2beed75e080a91bb2e268dc5fbcf4`；默认分支 `main`；访问日 2026-11-15。
- **代码位置与 README 不符**：README 的目录图写有 `src/flightrisk/`、`scripts/`、`configs/`、`tests/` 和 `make all`，但仓库树里只有两个 notebook（`flight_disruption_story.ipynb` 2.7 MB、`airport-flight-delay-regim (2).ipynb`）和 `results/`。实现无法按 README 的脚本复现，本轮未运行。
- **输出可核验**：`results/metrics/*.json` 与 13 张图在仓库内；例如 `hypotheses.json` 的 H6 `rel_brier_improvement = 0.1103`，与 README 的 +11.0% 一致；H2 的 0.2169 与 +21.7% 一致。说明 README 数字确实由结果文件生成。
- **许可**：GitHub API 返回 `license: null`，根目录无 `LICENSE`。按"无适用许可只引用、不复制"处理。
- 与项目的差异：目标是**起飞**延误且含取消；信息集含实时状态；测试年份在 2025-06 之后。与本项目不可直接比较。

### 2.2 nguyenhuynh110907-ops/bts-flight-delay-prediction

- README blob `e72d3a567412f887a6487d034bd19a6bc9818219`；访问日 2026-11-15。
- **代码已读**（`src/flight_delay/features.py`）：特征只取 `FlightDate`、航司、起降机场、`CRS*` 计划时刻/时长、距离；`prepare_labeled` 要求 `Cancelled = 0`、`Diverted = 0` 且 `ArrDel15 ∈ {0,1}`，缺失标签不填 0。与自述的"schedule-only"一致。
- **输出已读**（`reports/metrics.json`）：测试月正类率 0.23449；逻辑回归 PR-AUC 0.32889、ROC 0.63735、Brier 0.17330；LightGBM PR-AUC 0.32436、ROC 0.64080、Brier 0.17488；阈值在验证月按 F1 选为 0.192。与 README 的四舍五入值一致。
- **许可**：MIT（`LICENSE` 文件与 README 均声明）。
- 抽取方式：每月最多 10 万班，300k / 100k / 100k 行；与本项目"每 4 天取 1 天"的抽样不同。

### 2.3 sharonteo/ai-flight-delay-prediction

- README blob `768291b257eef3d96aa7b1068a78138ee1af232b`；访问日 2026-11-15。
- **代码已读**（`model_flights.py`）：特征为航司、起降机场、星期、日、计划起降时刻、计划时长、距离；`CANCELLED == 0 & DIVERTED == 0` 且 `dropna(subset=["ARR_DEL15", "CRS_ELAPSED_TIME"])`；切分点固定为 2026-06-24。与自述一致。
- **正类率**：README 的 22.2% 是 `DummyClassifier(strategy="prior")` 的 PR-AUC；常数预测的平均精度等于正类率，因此可确认测试期正类率约 22.2%。
- **许可**：GitHub API `license: null`，无 `LICENSE` / `LICENSE.md`。只引用，不复制代码。
- 数据期是 2026-06，晚于本项目的 2025-06；月份、信息集、切分都不同。

## 3 为什么这些分数不能与本项目排在一起

| 维度 | 本项目 | 三个外部项目 |
| --- | --- | --- |
| 标签 | 到达延误 ≥15 分钟，剔除取消/改航 | 起飞延误或含取消（sabarishknight）；到达延误（另两个） |
| 预测时点 | 计划起飞前 2 小时 | 同为 T−2h 或计划时点，但可用信息集不同 |
| 信息集 | 计划信息 + 来程飞机状态 + 出发机场近况 | 仅计划信息（nguyen、sharonteo）；完整实时状态（sabarishknight） |
| 切分 | 2024-07–2025-04 训练、05 验证、06 固定测试 | 2025 年单月、2026 年单月、2022–2026 多年 |
| 测试期正类率 | 0.289 | 0.234 / 0.222 / 未给出 |
| 指标 | PR-AUC 为主（当前 0.6883；第一轮 0.7040 为历史口径），附 Brier 与固定代价 | 多为 PR-AUC / ROC，指标定义不完全一致 |

PR-AUC 随正类率和测试分布变化，随机基准等于正类率。本组当前测试 PR-AUC 为 **0.6883**（`reports/tyx/metrics.csv`，第二轮回溯口径）；第一轮的 0.7040 是旧特征口径，只作历史。因此 0.6883 不能与 0.748、0.410、0.324 比高低；本组不宣称达到任何外部项目的水平。

## 4 复现与停止

- 三个项目都需要重新下载 BTS 数据（nguyen 约 135 MB、sabarishknight 为 65 个月文件）并重新训练，超出本轮 90 分钟核验预算与 LSY 的算力预算，**均未复跑**。
- 停止理由：已取得"设定差异、许可状态、指标口径"这三类证据；继续复现不会改变本项目"同数据、同协议、同信息集比较"的结论。
- 结论写法限定为："本轮预算与所测试方案内未发现值得采用的改进"；不使用"公开最佳""所有高分项目都泄漏"等表述。

## 5 引用与许可处理

- 有许可（MIT，nguyen）：可以引用代码；本轮仍只引用数字与设定。
- 无许可（sabarishknight、sharonteo）：只引用 README 数字与设定描述，不复制代码。
- 所有外部数字标注"作者报告"，并保留 URL 与访问日；本组复现结果只来自 `reports/` 下由真实数据生成的表。
