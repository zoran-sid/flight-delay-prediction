# ZC 第二轮审核交接

> 2026-11-16 整合补充：LSY/TYX 第二轮交付已合入，全测试现为 169 passed、0 skipped；真实 all、固定候选实验和 check 通过。统一结果及输入版本见 [整合记录](../../docs/integration-round-2.md) 与 `round2_merge_manifest.json`。下列 155 项为 11 月 15 日 ZC 交付时的历史验证记录。

状态：代码、自动测试和真实数据验证已完成；个人审核待 ZC 本人实际完成，AI 不代签。任务见 [Issue #13](https://github.com/zoran-sid/flight-delay-prediction/issues/13)，交付见 [PR #19](https://github.com/zoran-sid/flight-delay-prediction/pull/19)。

## 建议阅读顺序

1. `experiment_plan.md`：采用依据、固定参数和停止规则。
2. `flightdelay/features/context.py`：供体集合、参考钟、来程和机场事件门控。
3. `docs/contracts.md` §5.1：新旧接口、下游重建和回溯假设。
4. `tests/zc/test_round2_context.py`、`tests/integration/test_round2_context.py`：具体反例。
5. `ablation.csv`、`lead_time_curve.csv`、`context_audit.csv`：真实结果和约束检查。

## 实际自动验证

- `python -m pytest`：155 passed，0 skipped；原验收期望值未改。
- 新增原始集合、午夜、未来事件、最大支持时钟图、重复计划、六月排除和端到端测试。
- `all --sample`、`check --sample`、`audit --sample`、`ablation --sample`、`leadcurve --sample`：输出隔离到样例工作区。
- 真实 `all`、`audit`、`ablation`、`leadcurve`、`check` 的退出码、耗时、数据校验、库版本和计算代码提交见 `run_manifest.json`。
- 样例 ablation/leadcurve 固定单线程，避免小型 CI 上线程过量；本地实测约 3.2 / 9.4 秒。真实实验仍为已登记的 8 线程，结果和清单未变。
- 数据 SHA-256：`2499c91ff71e6ef46258c34d28e285515d7ce32d77d23235494591cf69cb29d6`，保持不变。

## 一个可手算的边界例子

这是隔离排序逻辑的构造例子，不作为真实数据结果引用。

前段在 A 机场 10:00 起飞，B 机场 09:30 到达，计划时长 30 分钟，因此 B 的钟比 A 慢 60 分钟；后段在 B 09:50 起飞。

- 比较当地 hhmm 会把 09:50 排在 10:00 前，顺序错误。
- 换到 A 参考钟，后段为 10:50，正确排在前段之后。
- 后段起飞前两小时的 T = B 07:50 = A 08:50；前段尚未起飞，只能报未起飞，不能用最终到达延误。
- 若仅为门控检查将提前量设为 0，09:30 < T=09:50，状态为已到达，计划过站 20 分钟。
- 机号在 T 时已知仍是回溯假设；这个测试未恢复历史换机记录。

`test_clock_graph_uses_global_support_instead_of_first_path` 是另一反例：一条错误 A→B 边不能压过 10 条 A→C 与 20 条 C→B 一致记录。现在按支持数构造最大生成森林；仍有矛盾的前序禁用。

## 本人需理解的选择

- 供体不按最终取消/改航/标签筛选，而目标仍要求有标签。
- 频次与时长填补仅用同日计划，与第一轮全期频次不同。
- 逐日参考钟与真实 UTC、日内夏令时转换的区别。
- 四组加入顺序与能支持的结论；计划对照不等于完整模型的来程独立效应。
- 为什么通过行为测试不能概括成完全在线可用。
- 0.7040→0.6883 是整套修正的结果，不能归因到一项，也不能据六月回选方案。

## AI 使用与人工确认

Codex 用于审查、实现、测试、实验运行和文字整理；YHT/GSB 自己的 AI 记录保留在各自 review。真实数字由程序生成，个人解释与审核由成员完成。

- [ ] 我已阅读上下文构造、参考钟及事件门控代码。
- [ ] 我已独立手算例子并定位对应测试。
- [ ] 我能在真实 CSV 中定位主要数字并解释口径修正。
- [ ] 我理解机号、取消时刻、跨日与参考钟的限制。
- [ ] 我能在两分钟内说明贡献并回答三个问题。
- [ ] 我已检查 PR 差异、验证结果与成员衔接。

个人确认日期与意见：待 ZC 本人填写。

## 2026-11-17 第三轮整合自动核验

四个成员材料已整合，169项测试通过、样例all/check和真实check通过，原始/特征/预测哈希核对一致；本轮未新增搜索或重训。报告、原生表图PPT、讲稿、问答、引用和可复现说明已生成，详见docs/final/。本人未完成的原审核项继续保留，ZC实际讲述与计时、LSY交叉复核及全组演练待真实执行。
