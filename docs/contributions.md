# 成员贡献与交付索引

更新：2026-11-15。按可核验工作记录贡献，不以提交数或测试数比较工作量。

| 成员 | 第一轮 | 第二轮当前交付 | 个人材料 |
| --- | --- | --- | --- |
| YHT | [PR #6](https://github.com/zoran-sid/flight-delay-prediction/pull/6) | [Issue #11](https://github.com/zoran-sid/flight-delay-prediction/issues/11)、[PR #17](https://github.com/zoran-sid/flight-delay-prediction/pull/17)：已合入边界、标签、时钟与人群审计，新表由 ZC 生成 | [summary](../reports/yht/summary.md)、[review](../reports/yht/review.md) |
| GSB | `a5ec16f`、`61a6d5d`、`045646e`、`e257d4a` | [Issue #12](https://github.com/zoran-sid/flight-delay-prediction/issues/12)、[PR #18](https://github.com/zoran-sid/flight-delay-prediction/pull/18)：已合入每日图、解释与对照，重要性已重跑，文字待核对新结果 | [summary](../reports/gsb/summary.md)、[review](../reports/gsb/review.md) |
| ZC | [PR #7](https://github.com/zoran-sid/flight-delay-prediction/pull/7)、[PR #10](https://github.com/zoran-sid/flight-delay-prediction/pull/10) | [Issue #13](https://github.com/zoran-sid/flight-delay-prediction/issues/13)、[PR #19](https://github.com/zoran-sid/flight-delay-prediction/pull/19)：原始上下文、共同参考钟、防泄漏反例、消融、提前量及本次整合；个人审核待完成 | [summary](../reports/zc/summary.md)、[review](../reports/zc/review.md)、[方案](../reports/zc/experiment_plan.md) |
| LSY | [PR #8](https://github.com/zoran-sid/flight-delay-prediction/pull/8) | [Issue #14](https://github.com/zoran-sid/flight-delay-prediction/issues/14)：模型、回溯与校准扩展尚未纳入本次 ZC 交付 | [summary](../reports/lsy/summary.md) |
| TYX | [PR #9](https://github.com/zoran-sid/flight-delay-prediction/pull/9) | [Issue #15](https://github.com/zoran-sid/flight-delay-prediction/issues/15)：按日区间、代价与失败案例尚未纳入本次 ZC 交付 | [summary](../reports/tyx/summary.md) |

## 产出定位

- YHT：`label_reference_audit.csv`、`clock_audit.csv`、`cohort_audit.csv`。
- GSB：`daily_delay_rate.png`、`importance_lgbm.csv`、`importance_groups_lgbm.csv`；组和是单项重要性相加，区别于联合置换和重训消融。
- ZC：`feature_availability.csv`、`context_audit.csv`、`ablation.csv`、`lead_time_curve.*`、`run_manifest.json`。
- TYX 当前评价：`metrics.csv`、`metrics_ci.csv`、`metrics_at_threshold.csv`、三张分片表。

索引不替任何成员确认人工审核或评分。全组最终冻结按 [第二轮任务](round-2-tasks.md) 执行。
