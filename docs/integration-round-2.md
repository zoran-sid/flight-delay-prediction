# 第二轮整合记录

更新：2026-11-16。五个模块的第二轮实现已整合；各成员的个人审核由本人确认。

## 本轮合并与修正

YHT 的 [#17](https://github.com/zoran-sid/flight-delay-prediction/pull/17)、GSB 的 [#18](https://github.com/zoran-sid/flight-delay-prediction/pull/18) 已先行合入。本次再合入 ZC [#19](https://github.com/zoran-sid/flight-delay-prediction/pull/19)、YHT 文档修正 [#20](https://github.com/zoran-sid/flight-delay-prediction/pull/20)、LSY [#21](https://github.com/zoran-sid/flight-delay-prediction/pull/21)、TYX [#22](https://github.com/zoran-sid/flight-delay-prediction/pull/22)。#22 经用户授权，在整合验证通过后转正式并合并。

整合审查发现 LSY 独立入口会先校验全表、再排除六月，使已排除的六月异常值仍可阻止验证实验。现已先截取训练/验证期，再校验；新增回归测试先复现失败、修复后通过。LSY 实验和 TYX 评价新增输入哈希与特征版本记录，成员小结中的当前指标统一对齐真实输出，保留第一轮调参表为历史记录。

## 统一结果与停止决定

固定 20 个特征、提前量 120 分钟、种子 6163；正式 LightGBM 继续使用 400 棵树、学习率 0.05、127 个叶节点。原始数据未改，SHA-256 为 `2499c91ff71e6ef46258c34d28e285515d7ce32d77d23235494591cf69cb29d6`。

| 检查 | 统一结果 | 采用决定 |
| --- | --- | --- |
| LSY 四个预登记候选 | 五月基线 PR-AUC 0.609220；最高 `lgbm_leaf255` 为 0.609918，增益 0.000698 | 未达 0.003 门槛，无候选进入历史回溯，停止追加搜索 |
| 五月分半校准诊断 | LSY 后半 raw/isotonic/sigmoid Brier 为 0.128769/0.128994/0.128964 | 保留现有正式方案；不以六月选择校准 |
| 固定六月主模型 | PR-AUC 0.688318、ROC-AUC 0.791047、Brier 0.150073 | 如实报告新上下文口径结果 |
| 不确定性 | 航班级 PR-AUC 95% 区间 0.6848–0.6915；日期整组区间 0.660250–0.716193 | 分开标明抽样单位；日级仅 8 个抽样日 |
| 同日期配对比较 | LGBM − logreg PR-AUC 0.107644，日级 95% 区间 0.096250–0.124655 | 作为固定模型比较证据 |
| 代价 5:1 操作点 | 验证选阈值 0.14；六月 recall 79.80%、precision 43.99%；每千班约 524 提醒、58 漏报、294 误报 | 按业务代价假设解释，并结合人工容量使用 |

TYX 还输出固定代价比 1/2/5/10 的敏感性表及按 flight_id 规则选择的 12 个失败案例，不从案例推断未观测原因。LSY 和 TYX 的分半校准分别实现 sigmoid，细节见 `reports/tyx/evaluation_manifest.json`；保留各自完整结果，不要求逐位相同。正式校准模型仍在完整五月拟合，两种分半诊断均不替换它。

六月在第一轮已查看，本轮是固定报告期。ZC 四组消融与 120 分钟曲线仍沿用相同特征及参数，其完整组已与本次主模型核对一致。模型改进停止决定来自验证门槛，不来自与外部不同数据项目的分数横比。

## 验证与复现

- 全部测试：169 passed，0 skipped；原验收期望值未改。额外执行整合测试 4 passed。
- 样例 `all/check` 与 LSY 独立入口通过；样例指标仅用于开发验证。
- 真实 `all`、LSY 独立入口、`check` 均退出 0，分别约 129、95、2 秒；最多 8 线程，无新增搜索、GPU 或付费算力。
- 计算代码提交 `883b2565761ffd3443bcaa1c9410e0d936a537b4`、命令及耗时见 [统一运行记录](../reports/zc/round2_merge_manifest.json)。LSY/TYX manifest 绑定同一特征 SHA-256 `143cf6758162306ee9596ff9d9133c714f6d61ff449d8847fbd50851232334fa`。

```bash
python -m pytest
python main.py all --sample
python main.py check --sample
python -m flightdelay.models.round2 --sample
python main.py all
python -m flightdelay.models.round2
python main.py check
```

`all` 不自动运行 LSY 固定候选实验。个人工作与材料见 [贡献索引](contributions.md)；当前自动验证完成不等同于成员已完成个人审核或课程最终提交。

---

# 2026-11-15 ZC 交付历史记录

日期：2026-11-15。覆盖本次 ZC 的实现、验证、结果和交接；全组最终冻结仍待 LSY/TYX 交付及成员审核。

合同变更交付：[PR #19](https://github.com/zoran-sid/flight-delay-prediction/pull/19)，关联 [Issue #13](https://github.com/zoran-sid/flight-delay-prediction/issues/13)。

## 输入与范围

已包含 GSB [PR #18](https://github.com/zoran-sid/flight-delay-prediction/pull/18)，并审阅、合入 YHT [PR #17](https://github.com/zoran-sid/flight-delay-prediction/pull/17)。ZC 修改特征、共享入口和本人成果；其他成员 CSV/PNG 统一生成，未替其改写个人小结。

原始 parquet 不改，SHA-256 为 `2499c91ff71e6ef46258c34d28e285515d7ce32d77d23235494591cf69cb29d6`。第一轮基线和结果保留在提交 `d18cf3c`，不能把两套特征口径混写为同一实验。

## 正确性工作

1. **供体与标签分开。** 原始上下文含 1,789,161 条计划，目标含 1,758,020 条有标签航班。计划成员不由最终取消/改航/到达标签决定；缺失事件不算已发生。
2. **共同参考钟排序。** 同日计划时差按支持数形成最大生成森林，分量内统一参考钟，再排序同机航段，事件要求严格 `< T`。
3. **预处理范围。** 频次和时长填补限同日计划，六月计划不改变五月特征；按计划键去重，拥堵保留完整当地日期小时。
4. **边界与假设。** 274 条时差约束不一致，另 1 条缺时长，这 275 个前序禁用来程状态。历史机号、计划和取消通知快照不可恢复；逐日参考钟不等同于精确 UTC/日内夏令时转换，不虚构缺失日历史。
5. **对照与复现。** `features_metadata.json` 标明新路径；无 context 旧函数保留历史验收，正式入口始终提供 context。

最初简单图遍历的低支持边问题由训练/验证期计划约束及人工反例发现，改用最大支持生成森林后执行必要重建。最初中间结果在 `artifacts/real/zc_initial_clock_diagnostic/` 留存；修复理由写入预定方案，没有改参数或据六月追分。

## 预定结果

固定 LightGBM 参数 `400 / 0.05 / 127`、种子 6163、提前量 120 分钟和相同目标行。完整精度见 `reports/zc/ablation.csv`。

| 特征集 | 列数 | 五月 PR-AUC | 六月 PR-AUC | 六月 ROC-AUC | 六月 Brier |
| --- | --- | --- | --- | --- | --- |
| 计划 | 9 | 0.3183 | 0.3963 | 0.6592 | 0.2062 |
| 加拥堵 | 11 | 0.3211 | 0.3977 | 0.6614 | 0.2048 |
| 加来程 | 16 | 0.5931 | 0.6613 | 0.7744 | 0.1587 |
| 完整，加机场状态 | 20 | 0.6092 | 0.6883 | 0.7910 | 0.1501 |

前两组是不依赖机号/来程的计划信息对照；变量间存在交互，加入增量不是独立因果效应。第一轮完整模型六月 PR-AUC 为 0.7040，本轮为 0.6883；多项口径同时变化，不能归因到一项修复。采用依据是正确性反例，新增追分候选为 0/2。

六月仍为 159,937 条、延误率 28.90%；完整模型阈值 0.5 的 accuracy 为 79.53%。验证期代价 5:1 选择阈值 0.14，六月 recall 79.80%、precision 43.99%、accuracy 64.79%。航班级 PR-AUC 95% 区间为 0.6848–0.6915，不是 TYX 第二轮的按日区间。

提前量曲线保留全部预定提前量；120 分钟行须与完整模型一致。已起飞参照使用实际起飞延误，是不同信息条件，不作为主结果。

## 验证与复现

- 全部测试：155 passed，0 skipped；原验收期望值未改。
- 样例 all/check 及 audit/ablation/leadcurve 入口在独立样例工作区验证。
- 真实命令的退出码、墙钟时间、数据校验、库版本和计算代码提交见 `reports/zc/run_manifest.json`。

```text
python -m pytest
python main.py all --sample
python main.py check --sample
python main.py all
python main.py audit
python main.py ablation
python main.py leadcurve
python main.py check
```

计算环境：Python 3.12.15、NumPy 2.5.4、pandas 3.1.1、scikit-learn 1.9.1、LightGBM 4.7.0；实验最多 8 线程，无 GPU、付费算力或外部训练数据。拉取合同变更后先重跑 all，不复用旧特征或模型。

## 交接

- YHT：新质量表已生成；其同机前序审计按第一轮排序定义，不等同于新排序统计。
- GSB：日图和新重要性已重跑，小结的旧数字和口径需核对。
- LSY：重建新特征后再运行登记的候选、回溯和校准；本次不替代其模型选择任务。
- TYX：用同版预测表补按日区间、配对差值、代价和固定失败案例；现有航班级区间不混写为按日结果。
- ZC：代码、实验和个人材料已准备，个人审核与 LSY 交叉审阅待完成，最终全组汇总时更新状态。

个人贡献见 [索引](contributions.md)，ZC 手算例子与待确认项见 [review](../reports/zc/review.md)。
