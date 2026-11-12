# 五人任务安排

更新日期：2026-11-13。目标是两周内完成，即 **2026-11-27** 前；课程公布的截止日期若更早，以课程为准，并按第 5 节倒推。

## 1 做法：骨架已定，各自填空

仓库里已经有一条能跑通的流水线。每个模块里有两类函数：

- **已实现的最小版本**：保证全流程从第一天起就能跑。
- **待完成的函数**：函数名、参数、返回的列名和计算口径都写在文档字符串里，函数体只有一句 `pending("成员", "任务")`。

你要做的是把自己模块里的 `pending(...)` 换成实现。实现之后：

- 流水线自动调用它，产出自动写入 `reports/<缩写>/`，不需要改别人的文件，也不需要改 `main.py`。
- `tests/<缩写>/test_acceptance.py` 里对应的验收测试从“跳过”变成“通过”。验收测试全部通过，就是这项任务的完成标准。

查看自己还剩什么：

```bash
python -m pytest tests/<缩写>        # 末尾列出的 SKIPPED 就是还没实现的函数
python main.py all --sample          # 运行时打印“待完成（成员）：…”
```

接口已经固定，五个人互不等待：上游没写完时，下游用骨架的最小版本和 `flightdelay/sample.py` 的合成表照常开发。

## 2 各成员任务

每人 3 项代码任务（有验收测试）加 1 项文字或整合任务，工作量大致相当。“选做”在必做完成后再考虑。

### 2.1 YHT：数据获取、清洗与质量

文件：`flightdelay/data/`、`tests/yht/`、`reports/yht/`、`docs/data.md`

已有：下载、读取压缩包、最小清洗（去掉取消和改航航班、生成标签）、缺失率表、航班状态表。

| 必做 | 位置 | 完成后得到 |
| --- | --- | --- |
| 1 `daily_coverage` 每日覆盖表：每天的航班数、航司数、取消率 | `data/quality.py` | `daily_coverage.csv`，说明数据有没有缺天 |
| 2 `label_check` 核对我们的标签与 BTS 自带的 `ArrDel15` | `data/quality.py` | `label_check.csv`，说明标签可信 |
| 3 `anomaly_flags` 标记重复行、非法时刻、非正的距离和时长 | `data/clean.py` | 异常行自动从清洗表去掉，`cleaning_log.csv` 记录每条规则影响的行数 |
| 4 补全 [数据说明](data.md) 中标了“待补”的部分，写 `reports/yht/summary.md` | 文档 | 数据来源、一行代表什么、质量证据、覆盖范围与隐私 |

选做：支持多个月份并比较各月延误率（改 `config.MONTHS` 需走 contract PR）。

### 2.2 GSB：探索分析、统计关联与模型解释

文件：`flightdelay/eda/`、`tests/gsb/`、`reports/gsb/`

已有：按时刻、星期、航司统计延误率并画图；置换重要性（模型解释）。

| 必做 | 位置 | 完成后得到 |
| --- | --- | --- |
| 1 `add_interval` 延误率的置信区间；`daily_delay_rate` 每日延误率 | `eda/patterns.py` | 延误率表带区间，小样本分组不被误读；能看出异常日 |
| 2 `cramers_v`、`association_table` 候选变量与延误的关联强度 | `eda/association.py` | `association.csv`，给 TYX 选特征提供依据 |
| 3 `psi`、`period_shift` 训练期与测试期的分布差异 | `eda/drift.py` | `period_shift.csv`，说明时间切分下数据变了多少 |
| 4 在真实数据上读图表和置换重要性，写 `reports/gsb/summary.md` | 文档 | 3–4 个有数字支撑的发现，区分相关与因果，指出模型依赖什么 |

选做：`plot_daily_delay_rate` 每日延误率折线图（标出训练、验证、测试期）；延误原因构成（`carrier_delay` 等事后字段，只做描述）。

### 2.3 TYX：特征工程与防泄漏

文件：`flightdelay/features/`、`tests/tyx/`、`reports/tyx/`

已有：时刻与星期特征、航线与规模特征、特征目录（每个特征的含义和是否用到延误结果）。

| 必做 | 位置 | 完成后得到 |
| --- | --- | --- |
| 1 `congestion_features` 同机场同小时的计划航班数 | `features/congestion.py` | 2 个拥堵特征 |
| 2 `history_features` 航司、出发机场、到达机场此前各天的平滑延误率 | `features/history.py` | 3 个历史特征；`tests/integration/test_leakage.py` 自动检查没有用到当天或未来的结果 |
| 3 `rotation_features` 飞机当天的第几段、当天总段数 | `features/rotation.py` | 2 个轮转特征 |
| 4 维护特征目录 `CATALOG`，写 `reports/tyx/summary.md` | `features/catalog.py`、文档 | 每个特征的来源和可用时点；为什么这样做不会泄漏 |

选做：航线（出发地–到达地）的历史延误率；新增特征时在 `CATALOG` 加一行即可进入流水线。

### 2.4 LSY：基线、模型、调参与校准

文件：`flightdelay/models/`、`tests/lsy/`、`reports/lsy/`

已有：平均延误率基线、逻辑回归、训练与预测、模型保存与读取。

| 必做 | 位置 | 完成后得到 |
| --- | --- | --- |
| 1 `GroupRateBaseline` 按起飞小时查表的规则基线 | `models/baselines.py` | 模型 `hour_rate`：不用机器学习能做到多好 |
| 2 `tune` 只用训练期和验证期的网格搜索 | `models/tune.py` | `python main.py tune` 写出 `tuning_<模型>.csv` |
| 3 `calibrate` 概率校准 | `models/calibrate.py` | 模型 `logreg_cal` 自动加入比较 |
| 4 在 `registry.py` 加入树模型 `hgb` 及其搜索空间，按调参结果定参数；写 `reports/lsy/summary.md` | `models/registry.py`、文档 | 模型选择理由、搜索空间、训练耗时、与基线的差距 |

选做：`class_weight` 等处理类别不平衡的对比；训练天数与效果的关系。新增第三方库（如 LightGBM）需走 contract PR。

### 2.5 ZC：实验设计、评价、错误分析与整合

文件：`flightdelay/evaluation/`、共享文件（`config.py` `schema.py` `sample.py` `pipeline.py` `plotting.py` `todo.py` `main.py`）、`tests/zc/`、`tests/integration/`、`reports/zc/`、CI

已有：时间切分、PR-AUC 等指标、模型对比图、契约校验、全流程与防泄漏测试。

| 必做 | 位置 | 完成后得到 |
| --- | --- | --- |
| 1 `bootstrap_ci` 指标的置信区间 | `evaluation/uncertainty.py` | `metrics_ci.csv`：模型间的差距是否超过波动范围 |
| 2 `expected_cost`、`choose_threshold` 按漏报和误报的代价选阈值 | `evaluation/threshold.py` | `metrics_at_threshold.csv`：验证期选阈值，测试期只报告一次 |
| 3 `slice_metrics` 按航司、机场看模型在哪里表现差 | `evaluation/errors.py` | `slices_by_carrier.csv`、`slices_by_origin.csv` |
| 4 整合：审阅并合并 PR，保持 CI 通过，真实数据全流程重跑，写 `reports/zc/summary.md` | 仓库 | 最终结果表、失败案例、适用范围，以及一键复现的说明 |

选做：时间切分与随机切分的对比实验，展示随机切分会高估效果。

## 3 工作量对照

| 成员 | 代码任务 | 验收测试 | 自动产出的表 | 文字交付 | 报告段落 | 汇报 |
| --- | --- | --- | --- | --- | --- | --- |
| YHT | 3 个函数 | 8 项 | 3 张 | 数据说明、小结 | §2 数据来源、质量与责任，约 480 字 | 约 2 分钟 |
| GSB | 6 个函数（3 组） | 9 项 | 3 张，另有 3 张表加区间 | 小结 | §3 探索发现约 280 字；§7 解释、行动与限制约 200 字 | 约 2 分钟 |
| TYX | 3 个函数 | 7 项 | 7 个特征 | 特征目录、小结 | §4 特征与防泄漏，约 480 字 | 约 2 分钟 |
| LSY | 3 个函数加 1 个模型 | 8 项 | 2 个模型、调参表 | 小结 | §5 基线、模型与调参，约 480 字 | 约 2 分钟 |
| ZC | 4 个函数 | 9 项 | 4 张 | 小结、整合 | §1 问题与目标约 200 字；§6 评价设计与结果约 280 字 | 约 2 分钟 |

报告正文约 2,400 字，每人约 480 字；汇报 10 分钟，每人约 2 分钟，顺序与报告章节一致。每人的 `reports/<缩写>/summary.md` 是报告段落和汇报页的底稿，里面列出本人的 PR 和产出文件，汇报时可以直接指给老师看。

## 4 互相审阅

每个 PR 请下一位成员看一遍，重点看结论是否有数字支撑、有没有用到不该用的字段：

YHT → GSB → TYX → LSY → ZC → YHT（箭头表示“由后者审阅”）。

## 5 两周安排

| 日期 | 全员目标 |
| --- | --- |
| 11-13 至 11-15 | 克隆仓库，跑通 `python main.py all --sample` 和测试；下载真实数据跑一遍；读自己模块的待完成函数和验收测试 |
| 11-17（周二） | 每人至少 1 项代码任务合入 `develop` |
| 11-20（周五） | 3 项代码任务全部合入 `develop`，自己目录下的验收测试没有“跳过” |
| 11-21 至 11-23 | ZC 在真实数据上重跑全流程并提交 `reports/`；每人读自己的图表，写完 `summary.md` |
| 11-24 至 11-26 | 按 `summary.md` 合成报告与汇报页，全组通读一遍，排练并计时 |
| 11-27 | 提交；`develop` 合入 `main` 并打标签 |

进度落后时先保证必做的 3 项代码任务和小结，选做全部放弃也不影响完整性。
