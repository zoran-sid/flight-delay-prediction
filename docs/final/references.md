## 参考文献与结果来源

[1] Bureau of Transportation Statistics. Reporting Carrier On-Time Performance (1987–present). 使用 2024-07 至 2025-06，数据下载于 2026-11-13。字段说明 https://www.transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ 。

[2] Ke, G., Meng, Q., Finley, T., et al. (2017). LightGBM: A Highly Efficient Gradient Boosting Decision Tree. Advances in Neural Information Processing Systems 30. https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html 。

[3] scikit-learn developers. Probability calibration. https://scikit-learn.org/stable/modules/calibration.html 。

[4] scikit-learn developers. average_precision_score. https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html 。

[5] 本组项目仓库与统一结果，技术基线 6fbbc81，计算代码 883b256，结果版本 round2_raw_context_v1。https://github.com/zoran-sid/flight-delay-prediction 。指标、消融、候选、代价及案例分别见 reports/tyx/、reports/zc/ablation.csv、reports/lsy/candidate_validation.csv；输入哈希见 evaluation_manifest.json 和 round2_manifest.json。

以上外部方法与字段链接于 2026-11-17 核对。原始数据可用性与许可说明见 docs/data.md；美国政府材料的一般说明 https://www.usa.gov/government-copyright 。对外部项目的历史核验见 docs/benchmarks-round-2.md，其作者报告分数未用于本组模型选择。
