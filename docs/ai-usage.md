# AI 使用记录

用了生成式 AI 就记一行：做了什么，人工怎样核验。最终报告的 GenAI 使用说明从这里整理。

| 日期 | 成员 | 工具 | 用途 | 人工核验 |
| --- | --- | --- | --- | --- |
| 2026-11-13 | ZC | Claude Code | 生成项目骨架：共享契约、各模块最小实现、待完成函数的接口与验收测试、协作文档 | 样例全流程与全部测试运行通过；验收测试用临时参考实现验证可以通过（参考实现未入库）；真实数据上的运行待核验 |
| 2026-11-13 | ZC | Claude Code | 选定并生成仓库数据文件（BTS 12 个月、每 4 天取 1 整天）；在真实数据上比较“提前一天”与“起飞前 2 小时”两种预测时点，据此改定问题、特征接口与防泄漏测试；主力模型改为 LightGBM | 12 个压缩包大小与官网一致并通过完整性检查；真实数据全流程与契约校验通过；特征验收测试和防泄漏测试用参考实现验证能通过，并用两个故意泄漏的写法验证能被测试抓住 |
| 2026-11-13 | ZC | Claude Code | 实现三个特征函数：`congestion_features`、`inbound_features`、`airport_status_features` | 12 项验收测试和防泄漏测试通过；真实数据全流程重跑；ZC 待逐行复核实现与口径 |
| 2026-11-13 | ZC | Claude Code | 调研公开的航班延误项目并在本数据上复现其设定；实现提前量曲线实验 `features/lead_curve.py`；指标表加入准确率 | 曲线在真实数据上运行，2 小时一行与主流水线结果一致；其他模型和额外特征的对比只做了一次性实验，未入库 |
| 2026-11-13 | YHT | DeepSeek Harness（deepseek 模型） | 实现 YHT 的三个待完成函数（`daily_coverage`、`label_check`、`anomaly_flags`）和选做的月度汇总与图，补全 `docs/data.md` 的四处“待补”，写 `reports/yht/summary.md` | YHT 本人已复核：逐行看懂实现与文档，在真实数据上重跑 `python -m pytest tests/yht`、`python main.py clean`，核对 `reports/yht/` 下的表与文中的数字 |
| 2026-11-15 | ZC | Codex | 第一轮合并检查、解决 AI 使用记录冲突、补充校准的 scikit-learn 1.5 兼容处理和 CI、统一重跑真实 reports，整理 docs/integration-round-1.md | 自动核验：116 项测试通过、样例及真实流水线和契约检查通过；scikit-learn 1.5.2 与 1.9.1 各通过 15 项模型测试；整合变更供 ZC 人工复核 |
