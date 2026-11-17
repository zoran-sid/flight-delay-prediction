# GSB 第三轮审核记录

状态：AI 起草，**待 GSB 本人实际审核后确认**（AI 不代签）。分支 `gsb/round3-evidence-delivery`，PR 见文末。
本轮是纯文档交付：不改运行代码、不新增特征/模型/网格、不重跑训练；`reports/gsb/*.csv` 与 `*.png` 仍由 ZC 统一生成，个人分支不提交。

## 1 本轮提交范围

| 类型 | 文件 | 改了什么 |
| --- | --- | --- |
| 文档 | `reports/gsb/summary.md` | 更新为第三轮口径（当前 0.6883、第一轮 0.7040 只作历史）；补消融与失败案例；§3/§7 底稿 239 + 262 字 |
| 文档 | `reports/gsb/round3.md` | 新增：两页幻灯片草稿、2 分钟讲稿（405 字）、3 个问答、三张图规格、证据索引、引用与 AI 用途 |
| 文档 | `reports/gsb/review.md` | 本文件：手算例子改为当前口径，分开记录本轮检查、历史记录与待本人确认 |
| 文档 | `docs/benchmarks-round-2.md` | 本组分数改为 0.6883 并注明 0.7040 为历史；外部数字与许可结论不变 |
| 不提交 | `reports/gsb/*.csv`、`*.png`、`data/flights.parquet` | 由 ZC 统一重跑后提交；本轮未触碰 |

## 2 一个可手算的例子（当前口径）

用 `reports/tyx/metrics_at_threshold.csv` 的 `lgbm / test` 行与 `reports/tyx/cost_sensitivity.csv` 的 `strategy=lgbm, cost_fn=5, split=test` 行手算"每千班提醒、误报、漏报"：

- n = 159,937；`base_rate` = 0.2890075 → 正类 = 159,937 × 0.2890075 ≈ **46,223**
- `recall` = 0.7980443 → TP ≈ 46,223 × 0.7980443 ≈ **36,888**
- `precision` = 0.4398602 → 提醒总数 ≈ 36,888 ÷ 0.4398602 ≈ **83,860**
- 误报 ≈ 83,860 − 36,888 = **46,972**；漏报 = 46,223 − 36,888 = **9,335**
- 每 1,000 班：提醒 83,860 ÷ 159.937 ≈ **524.35**；误报 ≈ **293.71**；漏报 ≈ **58.37**；命中 ≈ 230.64

与 `cost_sensitivity.csv` 该行逐列对照：

| 列 | CSV 值 | 手算 | 是否一致 |
| --- | --- | --- | --- |
| `threshold` | 0.14 | 0.14（阈值由验证期选出） | 是 |
| `alerts_per_1000` | 524.3502128963279 | 524.35 | 是 |
| `false_negatives_per_1000` | 58.36673190068589 | 58.37 | 是 |
| `false_positives_per_1000` | 293.70939807549223 | 293.71 | 是 |
| `precision` | 0.43986024826204645 | 0.4399 | 是 |
| `recall` | 0.7980442636782554 | 0.7980 | 是 |

另可核对分期：`reports/gsb/daily_delay_rate.csv` 中 `split == "train"` 的 `flights` 求和 = 1,444,318、`delayed` 求和 = 286,351，相除得 19.83%；`test` 行求和 = 159,937 / 46,223 → 28.90%。

> 旧日志里的 513 / 280 / 232 来自第二轮旧口径（PR-AUC 0.704、recall 0.8034、precision 0.4529），已不适用；保留见第 4 节，只作历史。

## 3 本轮自动检查（2026-11-17）

环境无 `.git`（develop 压缩包解压副本），用 `git diff --no-index --check` 对照下载时的原包做等价检查；未改代码，无测试需要重跑。

| 检查项 | 方法 | 结果 |
| --- | --- | --- |
| 行尾空白 / tab / 结尾换行 | `git -c core.autocrlf=false diff --no-index --check` 对照原包（新文件对照空文件） | 4 个文件均 clean，无 whitespace 报错 |
| 数字来源一致 | 脚本比对 `summary.md`、`round3.md`、`benchmarks-round-2.md` 中 0.6883 / 524 / 294 / 58 与 `metrics*.csv`、`cost_sensitivity.csv`、`ablation.csv` | 一致；`0.6883` 出现 6/9/3 次，无 0.7040 未标历史的用法 |
| 引用路径存在 | 脚本检查 19 个被引用的 CSV / 文档 / 代码路径 | 全部存在，无缺失 |
| 字数 | 统计 §3 与 §7 底稿、讲稿正文 | 239 + 262 = 501 字（目标约 480）；讲稿 405 字 |
| 预计时长 | 405 字 ÷ 200 字/分钟 | 约 2 分 01 秒，与第 5 节分段表一致 |
| 改动范围 | 文件清单核对 | 只有 4 个 `.md`；未改 `*.py`、`tests/`、`data/`、`reports/**/*.csv|png` |

## 4 历史记录（保留，不再引用）

第二轮（2026-11-15，PR #18，基线 `6fbbc81` 之前的分支）的本地实测，留档说明口径变化：

| 项目 | 当时结果 | 现在状态 |
| --- | --- | --- |
| `pytest tests/gsb` | 24 passed | 已被第三轮基线 169 项全量测试取代 |
| `pytest` | 126 passed，0 skipped | 同上 |
| `main.py all`（真实数据） | clean 1,758,020 行；lgbm test PR-AUC 0.704 / ROC 0.803；阈值 0.14 | 当前 0.6883 / 0.791（上下文与时钟修复后统一重跑） |
| 手算每千班 | 提醒 513、命中 232、误报 280 | 当前 524 / 231 / 294（精确值 524.35 / 230.64 / 293.71） |

> 为什么保留：说明"0.7040 是旧特征口径"有据可查，而不是本轮凭空改数；同时也提醒：任何拿 513/280 做容量讨论的旧幻灯片都要替换。

## 5 技术选择（本轮一个）

**用"顺序消融阶梯图"而不是"单组移除"来解释各组贡献。** 现有 `reports/zc/ablation.csv` 是四档顺序加入（9 → 11 → 16 → 20 列），直接画阶梯柱状图就能读出"加入某组后的 PR-AUC 增量"；若改成单组移除，需要在同一训练行上重训 4 组 × 2 期 = 8 次，超出本轮"不重训"的约束，也不能复用已冻结的 `ablation.csv`。代价是台阶增量含与已加入特征的交互、且依赖加入顺序——所以图注与讲稿都写明"顺序增量，不是因果"，不把台阶差当成该组的独立贡献。

## 6 限制与上下游关系

- 限制：2025-06 是**固定报告期**（第一轮已查看），测试期只有 8 个抽样日；组间特征相关使"哪组更重要"不可简单相加；`importance_groups_lgbm.csv` 是组内求和，不是联合置换；275 条前序因时钟约束矛盾或缺时长被禁用来程状态（`docs/integration-round-2.md` 第 4 条）；外部三个项目是作者报告、未复跑，分数不可横比。
- 上游：ZC 的 `ablation.csv` 与上下文审计、275 条禁用清单；TYX 的 `metrics*.csv`、`cost_sensitivity.csv`、`failure_cases.csv`；YHT 的清洗表。
- 下游：ZC 汇总最终报告与幻灯片时按 `round3.md` 第 3 节规格重绘 F2/F3（F1 直接复用 `daily_delay_rate.png`）；@zoran-sid 按 Issue #25 交叉审阅。
- 不越界：GSB 不改 `reports/zc`、`reports/tyx` 的表，也不改共享文件；若发现上游数字矛盾，先给证据交 ZC 协调。

## 7 引用核对

- 内部：`reports/gsb/*.csv`、`reports/tyx/metrics*.csv`、`reports/zc/ablation.csv`、`docs/integration-round-2.md`、`docs/benchmarks-round-2.md`。逐条见 `round3.md` 第 7 节证据索引（17 行）。
- 外部：三个 GitHub 仓库的 README 与许可证声明（访问日 2026-11-15）；数字均标"作者报告"，无许可项目（sabarishknight、sharonteo）只引用不复制。
- 数据：`data/flights.parquet`（BTS 2024-07 至 2025-06，SHA-256 `2499c91f…29d6`），本轮未改。

## 8 待本人勾选的确认项

- [ ] 已亲手复核第 2 节手算的 524 / 294 / 58，并与 `cost_sensitivity.csv` 该行逐列对上
- [ ] 已读懂"顺序消融增量 ≠ 因果""分组重要性是组内求和"，能用自己的话解释
- [ ] 已确认 275 条禁用来程状态的描述与 `docs/integration-round-2.md` 一致
- [ ] 已逐条核对 `round3.md` 第 7 节证据索引的 17 行（文件、列、数值、口径）
- [ ] 已实际朗读讲稿并按秒表计时，时长与 `round3.md` 第 5 节分段表相符（目标约 2 分钟）
- [ ] 已确认三张图候选的规格可执行，且 F1 复用现有图未改动数据

> 以上由 GSB 本人完成后勾选；AI 起草不代替本人审核与计时。

## 9 AI 使用（本轮）

- 用途：读取 `reports/` 下现成 CSV/manifest 并整理数字；起草 `summary.md`、`round3.md`、本文件与 `benchmarks-round-2.md` 的段落；生成 F2/F3 的重绘规格；用脚本交叉核对数字、路径与字数。
- 未交给 AI 决定：结论是否成立、失败案例如何解释、是否复跑外部项目、是否采用某张图、个人审核与计时记录。
- 边界：AI 没有运行训练、没有改任何 CSV/PNG、没有替本人勾选第 8 节。

## 10 提交

- 分支：`gsb/round3-evidence-delivery`
- PR：目标 `develop`，关联 Issue [#25](https://github.com/zoran-sid/flight-delay-prediction/issues/25)；描述中写明"材料草稿，待 GSB 本人审核与计时"
- 合并策略：由 ZC/审阅人确认后合并；本人审核记录在 Issue 中回填
