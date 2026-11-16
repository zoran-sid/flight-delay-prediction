# YHT 审核记录（第二轮、第三轮）

> 状态说明：第 1–5 节与第 7 节是第二轮工作中的实现、验证与自查记录；第 6 节是第二轮本人审核项，**YHT 本人已确认完成**（2026-11-15）。第 8–9 节是第三轮的纯文档交付，其中第 8.3 节的 7 项审核已由 **YHT 本人确认完成**（2026-11-16）；AI 只记录确认事实，不代签、不代替本人说明。

## 1 分支、提交与 PR

- 分支：`yht/round2-quality-audit`，从 `develop`（`b0e5ecf`）切出。
- PR：到 `develop`，PR #17（<https://github.com/zoran-sid/flight-delay-prediction/pull/17>），关联 Issue #11（「[Round 2] YHT：数据与时钟质量审计」）。
- 改动范围（均在本人模块与分配文档内）：
  - `flightdelay/data/clean.py`：`_valid_hhmm`、`_minutes`、`anomaly_flags` 及文档字符串。
  - `flightdelay/data/quality.py`：`label_check` 的核对口径、新增 `label_reference_audit`。
  - `flightdelay/data/audit.py`（新）：`clock_audit`、`cohort_audit`。
  - `flightdelay/data/run.py`：生成三张审计表。
  - `tests/yht/test_round2.py`（新）：12 个测试。
  - `docs/data.md` 第 2、5、6、7、8、9、10 节；`reports/yht/summary.md`、`reports/yht/review.md`。
- 未改动：`data/flights.parquet`（sha256 `2499c91f…` 不变）、原 `tests/yht/test_acceptance.py` 的期望值、共享文件、他人模块。
- 三张 CSV（`label_reference_audit.csv`、`clock_audit.csv`、`cohort_audit.csv`）按 `docs/collaboration.md` 第 3 节由 ZC 统一重跑提交，本 PR 不提交生成物。

## 2 实际运行的命令与输出

全部命令在仓库根目录、bundled Python 3.12 下执行（`PYTHONIOENCODING=utf-8`）：

| 命令 | 结果 |
| --- | --- |
| `python -m pytest tests/yht` | 38 passed，0 skipped |
| `python -m pytest` | 128 passed（第一轮基线 116 + 本轮 12），0 failed / skipped |
| `python main.py all --sample` | 通过；evaluate 验证期最优 `lgbm`、阈值 0.10；explain 最重要特征 `inbound_delay` |
| `python main.py check --sample` | 清洗表 11,717 行、特征表 11,717 行、预测表 11,616 行，全部符合契约 |
| `python main.py clean`（真实） | 原始 1,789,161 → 清洗表 1,758,020 行，延误率 20.9%；生成三张审计表与既有质量表 |
| `python main.py all`（真实） | 通过；预测表 1,882,212 行 = 验证 153,765 + 测试 159,937 个航班 × 6 个模型 |
| `python main.py check`（真实） | 清洗表 1,758,020、特征表 1,758,020、预测表 1,882,212 均符合契约 |

## 3 可以手算复核的例子

1. **2400 的语义。** `_minutes([0, 2359, 2400]) == [0, 1439, 1440]`；计划起飞 24:00、到达 02:00、计划时长 120 分钟时，`crs_dep_ts` 落在 `flight_date + 1 天`，`crs_arr_ts` 是次日 02:00，`clock_shift_min == 0`。测试：`tests/yht/test_round2.py::test_minutes_maps_2400_to_next_midnight`。
2. **跨机场排序被排反。** `flight_id` 1,694,309（G4 222NV，2025-06-14，IND→PGD，17:49 起飞，时差 0）的“上一段”是 1,694,308（VPS→IND，16:59 起飞、19:52 到达，时差 +60）。16:59 + 60 = 17:59（IND 时钟），比本段 17:49 晚 10 分钟，计划过站 −123 分钟。
3. **计划负过站但飞得成。** `flight_id` 844,390（G4 188NV，2024-12-16，ABE→FLL，10:44–13:46，时差 0）与 844,393（同机同日 FLL→CAK，13:13 起飞）：计划过站 −33 分钟；实际 A 段 13:59 落地（+13 分钟），B 段 15:14 起飞（+121 分钟），实际过站 +75 分钟。
4. **参考标签缺失口径。** `label_reference_audit.csv` 中 `reference_missing` = 31,141 = `cancelled` 26,519 + `diverted` 4,622；`reference_missing_on_completed_flight` = 0。若把缺失填 0，`label_check` 的 agree 会从 1,758,020 变成 1,789,161，多出的正是没有到达的航班。

## 4 关键选择与理由

- **2400 保留为合法 hhmm，映射成 1440 分钟。** 24:00 是次日 0 点的常用写法；原来 `(hhmm // 100) % 24` 会把它折回当天 0 点，跨天判断少一天。原验收测试 `test_anomaly_flags_boundaries` 也要求 2400 合法，不能改成非法。
- **`label_check` 保持三行契约，只收紧“可比”的定义。** agree/disagree 只统计参考值为 0/1 的行；`unlabelled` 表示“我们或参考缺值”，三行合计等于参与核对的航班数。这样既不改下游依赖的列，也不会把缺失说成一致。
- **审计表按“表 + 检查项 + 行数 + 占比 + 例子 flight_id”组织。** 每一条结论都能定位到具体航班，评审不用相信文字；没有命中的检查项占比为 0、例子为空。
- **`cohort_audit` 的“可建模”直接取清洗表的 `flight_id`。** 不另写一套筛选规则，保证审计表与 `artifacts/real/clean.parquet` 一定对得上（合计 1,758,020，切分与月份都可加总回原始 1,789,161）。
- **生成物不进 PR。** 按 `docs/collaboration.md` 第 3 节，`reports/` 下的 CSV/PNG 由 ZC 统一重跑提交；本 PR 只留 `summary.md` 与 `review.md`。

## 5 发现的问题及处置

| 问题 | 处置 |
| --- | --- |
| `_valid_hhmm` 接受小数时刻（如 830.5），`inf` 也被 `between` 放过 | 增加“必须是整数、必须是有限数”两条，见 `tests/yht/test_round2.py::test_valid_hhmm_rejects_fractional_and_infinite` |
| `bad_distance` 用 `>0` 判断，`inf` 距离漏网 | 改为 `np.isfinite(distance) & (distance > 0)` |
| `bad_duration` 只判 `>0`，`inf` 漏网 | 改为“有值且不是有限正数”才算异常；缺失仍不算异常（原验收口径） |
| `_minutes` 把 2400 折回当天 0 点 | 改为 `(hhmm // 100) * 60 + hhmm % 100`，2400 → 1440 |
| `label_check` 用 `ArrDel15.fillna(0) == 1`，把缺失当“未延误” | 只比较参考值为 0/1 的行；缺失与越界都记 `unlabelled`，另出 `label_reference_audit` 说明缺失分布 |
| `docs/data.md` 把参考标签缺失写成“缺失 0 行、不会造成口径差异” | 改为“缺失 31,141 与取消/改航完全重合，缺失只能算不可比” |
| `docs/data.md` 写“没有缺天” | 改为“预期抽样日齐全”，并说明中间 3 天本来就不在样本里 |
| 高取消率日子写了无来源的天气归因 | 删除归因，只保留日期与取消率，注明需要可核验的事件来源 |
| 换钟前“落地早于起飞”3,435 行 | 确认是跨机场时钟直接相减造成的假象，换到同一时钟后为 0 行；写进文档，不改数据 |
| 同机前序 16,517 行计划过站为负、425 行排序被排反 | 写进 `clock_audit.csv` 与文档，并在 PR 里提请特征负责人考虑过站时间区间；数据层不删行 |
| 第一轮 PR #6 误提交了 `reports/yht/` 生成物，被 ZC 指出 | 第二轮只提交 `summary.md` 与 `review.md`，三张新表由 ZC 重跑 |

## 6 人工审核（YHT 本人已确认）

> 记录依据：YHT 本人于 2026-11-15 确认已完成下列审核。AI 未参与核对过程，也未替本人说明结论。

- [x] **YHT 本人已确认**：逐行看懂 `flightdelay/data/clean.py` 的 `_valid_hhmm`、`_minutes`、`anomaly_flags`，能说明 2400、1060、小数、`inf` 各自为什么合法或非法。
- [x] **YHT 本人已确认**：读懂 `flightdelay/data/quality.py::label_check` 与 `label_reference_audit`，能解释缺失为什么不能填 0 当一致。
- [x] **YHT 本人已确认**：读懂 `flightdelay/data/audit.py` 的两个函数，能用 `flight_id` 在清洗表里找到文中两个手算例子。
- [x] **YHT 本人已确认**：在本机重跑第 2 节全部命令，核对输出与表中数字一致（尤其是 1,758,020 / 31,141 / 23 / 3,435 / 16,517 / 425）。
- [x] **YHT 本人已确认**：确认 `docs/data.md` 与 `reports/yht/summary.md` 的措辞（预期抽样日齐全、无天气归因、无航司排名）符合自己的表达习惯。
- [x] **YHT 本人已确认**：确认三张 CSV 由 ZC 重跑提交的安排，并在 PR 描述里说明新表列名与口径。
- [x] **YHT 本人已确认**：练一遍 2 分钟提纲，能脱稿回答 summary 末尾的三个问答要点。
- [x] **YHT 本人已确认**：在 PR 描述与 `docs/ai-usage.md` 中确认 AI 用途与人工审核记录。

## 7 AI 使用说明

- 工具：DeepSeek Harness（deepseek 模型）。
- 用途：阅读第二轮任务与 Issue、实现上述三个函数与两个审计函数、补测试、用真实数据跑审计、更新 `docs/data.md`、`reports/yht/summary.md` 与本文件。
- 未由 AI 完成：第 6 节的核对过程本身（由 YHT 本人完成，本文件只记录确认事实）、PR 审阅与合并、汇报讲解。

## 8 第三轮（2026-11-16）：纯文档交付

> 状态：**YHT 本人已确认完成（2026-11-16）**。本轮只改文档，没有改运行代码、没有重跑训练；8.1 的自动核验由 AI 实际执行，8.3 的审核动作由本人完成，本文件只记录确认事实。

### 8.1 本轮实际完成的自动核验

| 检查 | 结果 |
| --- | --- |
| 分支与范围 | 从 `develop`（`17fb875`）切出 `yht/round3-data-delivery`，PR #31（ready for review）（<https://github.com/zoran-sid/flight-delay-prediction/pull/31>），交叉审阅人 @gghhcf；改动仅 `docs/data.md` 与 `reports/yht/{summary,round3,review}.md` |
| 只读核对脚本 `D:\work\verify_yht3.py`（仓库外；读 `reports/yht/*.csv`、`reports/zc/context_audit.csv`、`reports/tyx/{metrics,metrics_day_ci,cost_sensitivity}.csv`、`reports/zc/feature_catalog.csv` 与三份 Markdown） | `checks done, failures=0`：1,789,161 / 26,519 / 4,622 / 1,758,020 / 31,141 / 23 / 3,435 / 16,517 / 425 / 112 / 274 / 275、21 行 clock、16 行 cohort、0.688318 / 0.791047 / 0.150073、阈值 0.14、524.35 / 58.37 / 293.71 每千班、20 个特征与 6 个使用结果的特征，全部对上；文档不含旧口径与样例数字 |
| 字数与时长 | `summary.md` 报告段落 490 字符（447 非空格、312 汉字）；`round3.md` 讲稿 509 非空格字符，按每分钟 240 字约 2.1 分钟 |
| `git diff --check` | 无空白错误、无冲突标记 |
| 数据未改 | `data/flights.parquet` SHA-256 仍为 `2499c91ff71e6ef46258c34d28e285515d7ce32d77d23235494591cf69cb29d6`；三张审计 CSV 与 ZC 在 PR #19 重跑提交的版本逐字节一致 |

### 8.2 历史记录（本轮未重跑）

- 第二轮的 `pytest tests/yht` 38 passed、`pytest` 128 passed、真实 `main.py all/check` 与三张审计表 13 / 21 / 16 行，都是第二轮实际跑过并合并的记录；本轮没有改 `flightdelay/`、`tests/`，所以没有重跑 pytest 与 all/check。复现命令见第 2 节。
- 模型与代价数字属于 TYX 维护的 `reports/tyx/`，本轮只引用、未重算；2025-06 是第一轮已查看的固定报告期，本轮不据此做任何选择。

### 8.3 人工审核（YHT 本人已确认）

> 记录依据：YHT 本人于 2026-11-16 确认已完成下列审核。AI 未参与核对过程，也未替本人说明结论。

- [x] **YHT 本人已确认（2026-11-16）**：读完 `docs/data.md` 第 7 节的“两套口径”段，能指出 16,517 / 425 与 274 / 275 分别属于哪条路径。
- [x] **YHT 本人已确认（2026-11-16）**：读完 `reports/yht/summary.md` 的报告段落草稿与第三轮定稿说明，确认句式和数字是自己愿意在答辩里讲的。
- [x] **YHT 本人已确认（2026-11-16）**：读完 `round3.md` 第 1 节两页内容与第 3 节三个问答，确认没有夸大或越界表述。
- [x] **YHT 本人已确认（2026-11-16）**：按 `round3.md` 第 2 节讲稿实际计时一次，记录本人真实语速；超过 2 分 15 秒就删句，不改数字。
- [x] **YHT 本人已确认（2026-11-16）**：脱稿回答第 3 节三个问题，不看答案也能说出证据文件与关键数字。
- [x] **YHT 本人已确认（2026-11-16）**：确认全文没有样例数字、没有把 2025-06 说成“全新独立测试”、没有航司或机场排名。
- [x] **YHT 本人已确认（2026-11-16）**：确认第 9 节 AI 用途描述与实际一致。

## 9 第三轮 AI 使用说明

- 工具：DeepSeek Harness（deepseek 模型）。
- 用途：起草 `docs/data.md` 第 7 节的两套口径交接、`reports/yht/summary.md` 的第三轮定稿段与报告段落草稿、`reports/yht/round3.md` 全部内容；编写仓库外只读核对脚本 `D:\work\verify_yht3.py` 并运行一次。
- 未由 AI 完成：8.3 的审核动作本身（由 YHT 本人完成，本文件只记录确认事实）、PR 交叉审阅（@gghhcf）与合并、汇报计时与现场讲解。本轮未改运行代码、未重跑训练、未改动 `data/flights.parquet`。
