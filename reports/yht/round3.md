# YHT 第三轮：数据章节、质量证据与审核交接

> 状态：材料定稿（2026-11-16）。数字来自当前仓库里的 `reports/yht/*.csv`、`reports/zc/context_audit.csv` 与 `reports/tyx/*.csv`；不引用 `--sample` 输出，不重训、不新增候选。人工审核项见 `review.md` 第 8 节，**YHT 本人已确认完成（2026-11-16）**。

## 1 幻灯片内容草稿（1–2 页）

### 页 1：92 天样本、175.8 万个可建模航班

（YHT，约 60–70 秒）

- **来源**：BTS 官方准点数据（Reporting Carrier On-Time Performance），2024-07 至 2025-06 共 12 个月、7,064,418 条计划；许可与引用格式见 `docs/data.md` 第 1 节。
- **抽样**：从 2024-07-01 起每 4 天取 1 整天、保留当天全部航班，得到 92 天；按日期、航司、航班号、出发机场、计划起飞时刻排序，行号即 `flight_id`（`docs/data.md` 第 2 节）。
- **一行是什么**：一个美国国内直飞航段的一次计划执行，包含取消和改航；清洗表只保留有到达记录的 1,758,020 行（98.26%），31,141 行（1.74%）取消/改航不进建模表。
- **标签**：`is_delayed = ArrDelay >= 15`，与官方 `ArrDel15` 在 1,758,020 行上完全一致。
- **切分**：训练 76 天 1,444,318 行（延误率 19.8%）、验证 8 天 153,765 行（22.3%）、固定报告期 8 天 159,937 行（28.9%）。
- **一句话**：数据层交付的是“口径可核验的 175.8 万行”，不是“179 万行都进了模型”。

### 页 2：三个容易讲错的点

（继续约 50–60 秒）

- **缺失 ≠ 一致**：`ArrDel15` 缺 31,141 行，与取消 26,519 + 改航 4,622 完全重合；没有正常到达的航班缺参考值。填 0 再比，等于把没到达的航班算成准点。
- **时钟**：各机场时刻都是当地时间。23 行时差不是整小时（14 行是 5 分钟取整）；直接相减有 3,435 行“落地早于起飞”，换到同一时钟后为 0。
- **来程排序的两套口径**：第一轮按当地时刻排序，16,517 行计划过站为负、425 行排序被排反——这是“必须换钟”的证据；第二轮已改成逐日参考钟 + 事件严格早于 T，新口径下 274 条计划边与参考钟冲突、275 个前序不提供来程状态。两组数不能混用。
- **责任与边界**：92 天样本、15 家航司、350 个机场；没有天气字段就不给高取消率日归因；按月、按航司或机场的差异不作排名；数据不含乘客信息。

## 2 约 2 分钟讲稿

> 全文约 510 字（含括号内时间），按每分钟约 240 字约 2 分钟；实际速率先由本人演练测一次，再决定是否删句。

（0:00–0:15）我负责数据层：把 BTS 原始表变成能训练的清洗表，并给出“数据能不能用”的证据。

（0:15–0:45）数据是 BTS 2024 年 7 月到 2025 年 6 月，12 个月、706 万条计划。每 4 天取 1 整天，得到 92 天、1,789,161 条，一行是一个国内直飞航段。只留有到达记录的 1,758,020 条建模；31,141 条取消和改航不进模型，取消不是我们的问题。

（0:45–1:15）标签是到达延误不少于 15 分钟，和官方 ArrDel15 在 1,758,020 行上完全一致。但那 31,141 个缺失不能算“一致”：它们与取消、改航完全重合，只能记作不可比——填 0 等于把没到达的航班算成准点。

（1:15–1:50）时钟是这轮重点。时刻都是当地时间，直接比较有 3,435 行“落地早于起飞”，换到同一时钟后是 0。第一轮按当地时间排同机前序，跨时区时 425 行会把本段之后才起飞的航段当成上一段；所以改成逐日参考钟、只用 T 之前的事件，274 条冲突边和 275 个不可信前序不再提供来程状态。旧的 16,517 和 425 是问题证据，不是现在的错误率。

（1:50–2:00）结论只覆盖这 92 天样本：按月、按航司或机场的差异不作排名，汇总交给 ZC。

## 3 三个问答（带证据位置）

1. **官方参考标签有 31,141 个缺失，为什么不能填 0 当作核对成功？**
   缺失与取消、改航完全重合：`reports/yht/label_reference_audit.csv` 的 `reference_missing` = 31,141，`cancelled` + `diverted` = 26,519 + 4,622；`reference_missing_on_completed_flight` = 0，`reference_outside_0_1` = 0。`reports/yht/label_check.csv` 的 `agree` = 1,758,020、`disagree` = 0、`unlabelled` = 0。缺失只能记“不可比”；填 0 会把 31,141 个没有到达的航班算成准点，把口径从 98.26% 的可比较样本偷换成 100% 的“一致”。文档位置：`docs/data.md` 第 6 节。

2. **`clock_audit.csv` 里 16,517 行负过站、425 行排反，能不能说成当前来程特征的错误率？**
   不能。这些数按**第一轮本地时钟排序**计算：同机同日航段按各自机场的当地计划起飞时刻排序。第二轮 ZC 的 contract PR（[#19](https://github.com/zoran-sid/flight-delay-prediction/pull/19)，约定见 `docs/contracts.md` 第 5.1 节）把正式特征改成逐日参考钟排序，并要求事件严格早于 T。当前口径的边界在 `reports/zc/context_audit.csv`：`context_non_hour_clock_shift` = 112（原始计划口径，供体含取消/改航）、`schedule_edges_disagree_with_reference_clock` = 274、`inconsistent_or_unknown_duration_inbound_donors_disabled` = 275。两套计数不能相加或互相替换；旧数只用于说明“为什么必须换钟”。文档位置：`docs/data.md` 第 7 节。

3. **排除取消和改航之后，模型到底在预测什么？报告的结论怎么用？**
   预测对象是 1,758,020 个有到达记录的航班，标签为到达延误不少于 15 分钟；取消 26,519、改航 4,622 不参与训练与评价，也没有预测输出（预测表只对验证 153,765 + 测试 159,937 出 6 个模型的分数）。固定报告期的主模型 PR-AUC 为 0.688318、ROC-AUC 0.791047、Brier 0.150073（`reports/tyx/metrics.csv`，`lgbm`、`test` 行）；代价 5:1 下验证期选出阈值 0.14，报告期每千班约 524 提醒、58 漏报、294 误报（`reports/tyx/cost_sensitivity.csv`，`cost_fn=5.0`）。数据层只负责标签与排除口径；把结果用于排班时还要另配取消模型，而且提醒容量是业务假设，不是已验证的运营收益。文档位置：`docs/data.md` 第 6 节末与第 9 节。

## 4 证据索引

| 说明 | 文件 | 行 / 列 | 数值 | 口径 |
| --- | --- | --- | --- | --- |
| 原始计划航班 | `reports/yht/status_summary.csv` | `item=flights` 的 `count` | 1,789,161 | `data/flights.parquet` 全部行 |
| 取消 / 改航 | `reports/yht/status_summary.csv` | `item=cancelled` / `item=diverted` | 26,519 / 4,622 | `Cancelled=1` / `Diverted=1` |
| 建模目标 | `reports/yht/cohort_audit.csv` | `group=total` 的 `modellable` | 1,758,020 | 有到达记录（`ArrDelay` 有值） |
| 排除合计与比例 | `reports/yht/cohort_audit.csv` | `group=total` 的 `excluded` / `exclude_rate` | 31,141 / 0.017405 | 取消 + 改航 |
| 三切分 | `reports/yht/cohort_audit.csv` | `group=split` 三行 `modellable` | 1,444,318 / 153,765 / 159,937 | train / valid / test；排除率 1.76% / 1.18% / 2.07% |
| 延误率 | `reports/yht/status_summary.csv` | `item=delayed` 的 `share_of_flights` | 0.205078 | 分子为延误航班，分母为全部 1,789,161 条计划；有标签航班延误率为 20.870% |
| 标签一致 | `reports/yht/label_check.csv` | `item=agree/ disagree/ unlabelled` | 1,758,020 / 0 / 0 | 我们 `ArrDelay>=15` vs 官方 `ArrDel15` |
| 参考标签缺失 | `reports/yht/label_reference_audit.csv` | `check=reference_missing` | 31,141（1.74%） | `ArrDel15` 为空 |
| 缺失只发生在取消/改航 | 同上 | `reference_missing_on_completed_flight` / `cancelled_or_diverted_with_reference` | 0 / 0 | 正常到达航班不缺参考值 |
| 非整小时时差 | `reports/yht/clock_audit.csv` | `clean` 的 `non_integer_clock_shift` | 23（0.0013%） | `clock_shift_min % 60 != 0` |
| 换钟前后“落地早于起飞” | 同上 | `actual_arrival_before_departure_raw_clock` / `after_clock_shift` | 3,435（0.20%） / 0 | 直接比 `act_arr_ts` 与 `act_dep_ts`；换钟 = 到达时刻减 `clock_shift_min` |
| 跨午夜 / 22 点后 / 长延误 | 同上 | `arrival_next_day` / `departure_2200_or_later` / `arrival_delay_at_least_6h` / `arrival_delay_at_least_24h` | 57,903 / 55,147 / 5,986 / 148 | 计划到达日期落在次日；计划起飞 ≥22:00；`ArrDelay >= 360 / 1440` |
| 前序（第一轮本地排序口径） | 同上 | `same_day_predecessor` / `no_same_day_predecessor` / `unconnected_same_day_predecessor` / `predecessor_with_negative_scheduled_ground_time` / `predecessor_order_flip_after_clock_shift` | 1,321,673 / 436,347 / 15,555 / 16,517 / 425 | 同机同日按本地 `crs_dep_ts` 排序取前一航段 |
| 当前特征路径边界 | `reports/zc/context_audit.csv` | `context_non_hour_clock_shift` / `schedule_edges_disagree_with_reference_clock` / `inconsistent_or_unknown_duration_inbound_donors_disabled` | 112 / 274 / 275 | 原始计划 + 逐日参考钟，事件严格早于 T |
| 逐日覆盖 | `reports/yht/daily_coverage.csv` | `flights` 列 | 15,026–21,496（均值 19,447） | 每个抽样日全部计划航班 |
| 月度延误率 | `reports/yht/monthly_summary.csv` | `delay_rate` 列 | 12.19%–28.90% | 有标签航班 |
| 主模型（引用） | `reports/tyx/metrics.csv` | `model=lgbm, split=test` | PR-AUC 0.688318、ROC-AUC 0.791047、Brier 0.150073 | 固定报告期 159,937 行 |
| 代价 5:1（引用） | `reports/tyx/cost_sensitivity.csv` | `strategy=lgbm, split=test, cost_fn=5.0` | 阈值 0.14；524.35 / 58.37 / 293.71 每千班；precision 43.99%、recall 79.80% | 验证期选阈值，报告期评估 |

## 5 引用与 AI 用途

- **数据引用**：Bureau of Transportation Statistics, *Reporting Carrier On-Time Performance (1987–present)*, 2024-07 至 2025-06，2026-11-13 下载；许可与链接见 `docs/data.md` 第 1 节。
- **代码与结果版本**：分组材料基线为第二轮整合提交 `6fbbc81`；原始数据未改，`data/flights.parquet` 的 SHA-256 仍为 `2499c91ff71e6ef46258c34d28e285515d7ce32d77d23235494591cf69cb29d6`。本文数字全部从仓库内已提交的 CSV 读取，未引用样例输出。
- **AI 用途**：DeepSeek Harness（deepseek 模型）用于按 Issue 提纲起草本文件、`summary.md` 的定稿段落与 `review.md` 记录，并写了一个只读核对脚本逐条比对文中数字与 CSV。AI 未重跑训练、未修改运行代码、未代替本人做审核或计时；第 3 节的问答需由 YHT 本人脱稿回答。

## 6 与上下游的交接

- **上游（数据）**：`data/flights.parquet` 由 `python main.py dataset` 生成；本项目的 92 天抽样、33 列与排序规则就是 `flight_id` 的定义，下游按 `flight_id` 对接。
- **下游（特征）**：清洗表提供计划时刻、实际时刻、`clock_shift_min` 与标签；来程口径以 ZC 的 `context_audit.csv` 和 `docs/contracts.md` 第 5.1 节为准，不要用本文件的旧排序计数解释当前特征。
- **下游（模型 / 评价）**：本文件只给数据口径与排除比例；主模型指标（PR-AUC 0.688318 等）、日级区间与代价表由 TYX 维护（`reports/tyx/`），引用时标“固定报告期（第一轮已查看）”。
- **给 ZC**：报告 §2 可直接用 `summary.md` 的“报告段落草稿”（490 字符）；若压缩篇幅，优先保留 1,789,161 → 1,758,020、31,141 与缺失口径、参考钟交接这三组数字。
- **给 GSB**：画图或讲“来程特征”时不要用 16,517 / 425 当当前模型的错误率，用 274 / 275；两张表不能混在同一张图里。
