# 第二轮公开项目对照记录

核验日期：2026-11-15。下列数值是作者 README 的报告值，本轮规划阶段未复跑外部代码。记录的 blob SHA 固定了本次查阅内容；GSB 后续核对具体代码、指标文件和许可后更新证据状态。

| 原始来源 | 作者报告及设定概括 | 与本项目的差异 | README blob SHA |
| --- | --- | --- | --- |
| [sabarishknight/regime-aware-flight-delay-prediction](https://github.com/sabarishknight/regime-aware-flight-delay-prediction/blob/main/README.md) | T−2h 预测起飞延误至少 15 分钟或取消；LightGBM PR-AUC 0.748，正类基准 0.350；BTS 2021-01 至 2026-05 | 目标包含取消且预测起飞而非到达；数据年份、规模和测试期不同 | `f0d0f5f91fc2beed75e080a91bb2e268dc5fbcf4` |
| [nguyenhuynh110907-ops/bts-flight-delay-prediction](https://github.com/nguyenhuynh110907-ops/bts-flight-delay-prediction/blob/main/README.md) | 计划信息预测到达延误；2025-01 至 03 训练、04 验证、05 测试；LightGBM PR-AUC 0.324，正类基准 0.234 | 缺少来程/机场实时状态；按月抽样，测试月份不同 | `e72d3a567412f887a6487d034bd19a6bc9818219` |
| [sharonteo/ai-flight-delay-prediction](https://github.com/sharonteo/ai-flight-delay-prediction/blob/main/README.md) | 2026-06 计划信息预测到达延误；月内按日期切分；随机森林 PR-AUC 0.410，正类基准 0.222 | 一个不同月份、不同信息集与训练范围 | `768291b257eef3d96aa7b1068a78138ee1af232b` |

本项目第一轮为到达延误至少 15 分钟、T−2h、2025-06 测试，PR-AUC 0.704，正类基准 0.289。跨表数值只用于认识实验设定，不能直接排列模型优劣。

## 核验要求

每个来源补齐：URL、访问日、作者/提交、许可、代码位置、标签、排除规则、预测时点、输入可用时间、训练/验证/测试划分、测试期延误率、指标定义及是否复跑。重点排查本航班 `DepDelay`、实际时刻、延误原因等在 T−2h 尚未知的信息。

PR-AUC 随正类比例与测试分布变化。不同标签、提前量、信息集或切分的公开分数不能作为本项目必须达到的门槛。真正的效果比较在同一数据、相同时间协议和相同可用信息下完成。

## 研究停止口径

公开材料用于排查明显遗漏并确定简单可行的替代方案。若复现成本超出第二轮预算，记录原因并结束该分支；不要求全量下载或训练这些项目。
达到预算或预设收益阈值时可以停止模型搜索，结论写为“本轮预算与所测试方案内未发现值得采用的改进”。“公开最佳”“数据上限约 0.71”“所有高分项目都泄漏”等表述需要另外的系统证据，本记录不支持这些结论。
