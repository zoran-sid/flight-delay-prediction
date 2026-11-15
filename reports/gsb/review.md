# GSB 第二轮审核记录

状态：AI 起草，**待 GSB 本人实际审核后确认**（AI 不代签）。分支 `gsb/round2-evidence`，PR 见文末。

## 1 本次提交范围

| 类型 | 文件 |
| --- | --- |
| 代码 | `flightdelay/eda/patterns.py`（新增 `split_summary`、`plot_daily_delay_rate`）、`flightdelay/eda/run.py`（接入图表）、`flightdelay/eda/explain.py`（新增 `feature_group`、`group_importance`，并输出 `importance_groups_lgbm.csv`） |
| 测试 | `tests/gsb/test_round2.py`（10 项） |
| 文档 | `docs/benchmarks-round-2.md`、`reports/gsb/summary.md`、本文件 |
| 不提交 | `reports/gsb/*.csv`、`*.png`：由 ZC 统一重跑后提交，个人 PR 只带代码、测试和文字 |

## 2 本地实测（2026-11-15）

| 命令 | 结果 |
| --- | --- |
| `python -m pytest tests/gsb` | 24 passed（14 项原有 + 10 项新增） |
| `python -m pytest` | 126 passed，0 skipped |
| `python main.py all --sample` | 通过（合成样例，仅开发验证） |
| `python main.py check --sample` | 通过 |
| `python main.py all`（真实数据） | 通过；clean 1,758,020 行；lgbm test PR-AUC 0.704 / ROC 0.803；验证期选出阈值 0.14 |

环境：Python 3.10.4、pandas 2.3.3、NumPy 2.2.6、scikit-learn 1.7.2、LightGBM 4.7.0。
与整合记录的 Python 3.12 / scikit-learn 1.9.1 不同，但测试期指标与 `reports/tyx/metrics.csv` 一致（0.704 / 0.803），说明口径没有漂移。

**复跑记录**（2026-11-15 14:16，直接解压 PR 分支 `gsb/round2-evidence` 的原始压缩包运行，不是本地工作副本）：

| 检查 | 结果 |
| --- | --- |
| `pytest tests/gsb`（JUnit 统计） | 24 tests / 0 failed / 0 errors / 0 skipped，4.3 s，exit 0 |
| `pytest`（JUnit 统计） | 126 tests / 0 failed / 0 errors / 0 skipped，36.5 s，exit 0 |
| `main.py all --sample` + `check --sample` | 通过；清洗 11,717 行、特征 20 个、三张表符合契约 |
| `main.py all` + `check`（真实数据） | 通过；清洗 1,758,020 行、预测 1,882,212 行；lgbm test PR-AUC 0.704 / ROC 0.803；阈值 0.14 |

日志：`work/r2/verification-pr18.log`（本地记录，未提交进仓库）。

## 3 需要实际审核的文件（按优先级）

1. `flightdelay/eda/patterns.py`：`split_summary` 是否按航班加权、`plot_daily_delay_rate` 是否只读表不重算、是否不修改入参。
2. `flightdelay/eda/explain.py`：`_FEATURE_GROUPS` 的分组是否符合特征目录；负值组按 0 计份额是否可接受。
3. `tests/gsb/test_round2.py`：边界日期（`TRAIN_END`/`VALID_END` 当天归哪一期）、加权口径、份额口径。
4. `docs/benchmarks-round-2.md`：三个来源的许可与设定；两个无许可项目是否只引用未复制。
5. `reports/gsb/summary.md`：每条数字能否定位到 `reports/` 下的列/行。

## 4 一个可手算的边界例子

用 `reports/tyx/metrics_at_threshold.csv` 的 `lgbm / test` 行手算"每千班提醒与误报"：

- n = 159,937；base_rate = 0.2890 → 正类 ≈ 46,223
- recall = 0.8034 → TP ≈ 46,223 × 0.8034 ≈ 37,137
- precision = 0.4529 → 提醒总数 ≈ 37,137 ÷ 0.4529 ≈ 81,996；误报 ≈ 81,996 − 37,137 ≈ 44,859
- 每千班：提醒 513 条、命中 232 条、误报 280 条

与 `summary.md` 第 4 条一致。另可核对分期：`daily_delay_rate.csv` 中 `split == "train"` 的 `flights` 求和 = 1,444,318、`delayed` 求和 = 286,351，相除得 19.8%。

## 5 关键技术选择与理由

1. **图上的数字只从 `daily_delay_rate.csv` 读**，画图函数不重新聚合。这样 ZC 重跑后图与 CSV 永远一致，不会出现两个版本。
2. **分期延误率按航班加权**，不取每日延误率的简单平均。每日航班量在 17k–19k 之间波动，简单平均会偏移；测试用 10 班/90 班的极端例子固定了这个口径。
3. **分组重要性先按组合并、再截断负值**。同组特征高度相关，单看第一名会低估整组；负值视为噪声，不解释成"负作用"。
4. **校准模型（`*_cal`）的重要性不用于选模型**。它们在验证期拟合过校准映射，验证期指标偏乐观；`explain` 阶段照常输出，但报告只引用未校准的 `lgbm`。
5. **外部项目只读、不复跑**。复跑需重新下载 BTS 数据并训练，超出 90 分钟核验预算与本轮算力预算；且即使复跑，也不能改变"同数据同协议才可比"的结论。

## 6 发现并已处理的问题

- 第一轮小结写"延误率随时段单调上升"，实际 05 时最低、19–20 时见顶、21 时后回落 → 改为分段描述，并单列凌晨 0–4 时的小样本与宽区间。
- 第一轮写"20 时达到 30.3%"，实际 19 时 30.32%、20 时 30.29% → 改为"19–20 时见顶"。
- 第一轮的重要性数字（0.295 / 0.195）是调参前的 → 更新为调参后 0.309 / 0.202，并增加分组口径。
- 三个外部项目中两个没有许可证 → 在 `benchmarks-round-2.md` 写明许可状态，明确只引用不复制。

## 7 AI 使用

- 用途：实现 `split_summary` / `plot_daily_delay_rate` / `group_importance` 及测试；起草小结与对照文档；检索并核对三个外部仓库的 README、许可证和关键代码。
- 未交给 AI 决定：是否采用某条结论、是否把提醒容量写进报告、外部项目是否值得复跑。
- 待本人完成：实际运行第 2 节的命令、逐条核对第 3 节文件、手算第 4 节例子、在 PR 描述中写明 AI 用途。

## 8 待本人勾选的确认项

- [ ] 已在本地运行第 2 节的 4 条命令并看到上述结果
- [ ] 已读 `patterns.py`、`explain.py` 的改动
- [ ] 已手算第 4 节的提醒量与分期延误率
- [ ] 已核对 `summary.md` 的数字来源
- [ ] 已确认两个无许可项目只引用、未复制代码
- [ ] PR 描述已写明 AI 用途与人工审核范围

> 以上由 GSB 本人完成后勾选；AI 起草不代替本人审核。

## 9 提交

- 分支：`gsb/round2-evidence`
- PR：[#18](https://github.com/zoran-sid/flight-delay-prediction/pull/18)（目标 `develop`，关联 Issue #12；CI #31 通过）
