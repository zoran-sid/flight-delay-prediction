# 成员贡献与交付索引

更新：2026-11-16。按可核验工作记录贡献，不以提交数或测试数比较工作量。

| 成员 | 第一轮 | 第二轮当前交付 | 个人材料 |
| --- | --- | --- | --- |
| YHT | [PR #6](https://github.com/zoran-sid/flight-delay-prediction/pull/6) | [Issue #11](https://github.com/zoran-sid/flight-delay-prediction/issues/11)、[PR #17](https://github.com/zoran-sid/flight-delay-prediction/pull/17)：已合入边界、标签、时钟与人群审计，另有 [PR #20](https://github.com/zoran-sid/flight-delay-prediction/pull/20) 修正文档计数；新表由 ZC 统一生成 | [summary](../reports/yht/summary.md)、[review](../reports/yht/review.md) |
| GSB | `a5ec16f`、`61a6d5d`、`045646e`、`e257d4a` | [Issue #12](https://github.com/zoran-sid/flight-delay-prediction/issues/12)、[PR #18](https://github.com/zoran-sid/flight-delay-prediction/pull/18)：已合入每日图、解释与对照，重要性已重跑，小结数值已对齐统一结果 | [summary](../reports/gsb/summary.md)、[review](../reports/gsb/review.md) |
| ZC | [PR #7](https://github.com/zoran-sid/flight-delay-prediction/pull/7)、[PR #10](https://github.com/zoran-sid/flight-delay-prediction/pull/10) | [Issue #13](https://github.com/zoran-sid/flight-delay-prediction/issues/13)、[PR #19](https://github.com/zoran-sid/flight-delay-prediction/pull/19)：已合入原始上下文、共同参考钟、防泄漏反例、消融、提前量；整合中修复六月排除顺序、记录输入版本并统一结果；个人审核待完成 | [summary](../reports/zc/summary.md)、[review](../reports/zc/review.md)、[方案](../reports/zc/experiment_plan.md) |
| LSY | [PR #8](https://github.com/zoran-sid/flight-delay-prediction/pull/8) | [Issue #14](https://github.com/zoran-sid/flight-delay-prediction/issues/14)、[PR #21](https://github.com/zoran-sid/flight-delay-prediction/pull/21)：已合入固定候选、回溯停止规则与分半校准；统一重跑后无候选达门槛 | [summary](../reports/lsy/summary.md)、[review](../reports/lsy/review.md) |
| TYX | [PR #9](https://github.com/zoran-sid/flight-delay-prediction/pull/9) | [Issue #15](https://github.com/zoran-sid/flight-delay-prediction/issues/15)、[PR #22](https://github.com/zoran-sid/flight-delay-prediction/pull/22)：已合入按日区间、配对比较、代价敏感性、校准诊断与失败案例，真实结果已统一生成 | [summary](../reports/tyx/summary.md)、[review](../reports/tyx/review.md) |

## 产出定位

- YHT：`label_reference_audit.csv`、`clock_audit.csv`、`cohort_audit.csv`。
- GSB：`daily_delay_rate.png`、`importance_lgbm.csv`、`importance_groups_lgbm.csv`；组和是单项重要性相加，区别于联合置换和重训消融。
- ZC：`feature_availability.csv`、`context_audit.csv`、`ablation.csv`、`lead_time_curve.*`、`run_manifest.json`、`round2_merge_manifest.json`。
- LSY：`candidate_validation.csv`、`temporal_backtest.csv`、`calibration_validation.csv`、`round2_manifest.json`。
- TYX：`metrics_day_ci.csv`、`paired_pr_auc_ci.csv`、`cost_sensitivity.csv`、`calibration_validation.csv`、`failure_cases.csv`、`evaluation_manifest.json`；既有评价包括`metrics.csv`、`metrics_ci.csv`、`metrics_at_threshold.csv`、三张分片表。

索引不替任何成员确认人工审核或评分。全组最终冻结按 [第二轮任务](round-2-tasks.md) 执行。

## 第三轮交付入口

第三轮沿用五人模块，任务及交叉审阅人见 [任务总表](round-3-tasks.md)，总览为 [Issue #29](https://github.com/zoran-sid/flight-delay-prediction/issues/29)。YHT #24、GSB #25、ZC #26、LSY #27、TYX #28 用于记录本轮材料、PR、核验和本人实际审核；发布任务不表示已经完成。

## 第三轮整合状态 2026-11-17

LSY [#32](https://github.com/zoran-sid/flight-delay-prediction/pull/32)、TYX [#33](https://github.com/zoran-sid/flight-delay-prediction/pull/33)、YHT [#31](https://github.com/zoran-sid/flight-delay-prediction/pull/31)、GSB [#34](https://github.com/zoran-sid/flight-delay-prediction/pull/34) 已按收口顺序合入。ZC完成本人的 [第三轮材料](../reports/zc/round3.md)、全组报告、PPT和讲稿问答，详见 [最终材料](final/README.md)。材料整合和人工验收分开记录，完整状态见 [审查表](final/readiness-audit.md)。
