# 给 AI 编程助手的说明

这是一个五人课程小组项目：用 BTS 2025 年 6 月航班数据预测到达延误。你在帮其中一位成员完成他负责的模块。

## 先读

- `README.md`：怎样运行
- `docs/team-tasks.md`：这位成员的任务（先问清他是哪位成员）
- `docs/contracts.md`：模块之间的表结构和防泄漏规则

## 规则

1. 只改这位成员负责的文件：`flightdelay/<模块>/`、`tests/<缩写>/`、`reports/<缩写>/summary.md`。不要改 `config.py`、`schema.py`、`sample.py`、`pipeline.py`、`main.py`、别人的模块，也不要改 `tests/<缩写>/test_acceptance.py` 里的期望值。
2. 任务是把函数体里的 `pending(...)` 换成实现。函数名、参数、返回的列名和计算口径以文档字符串为准，不要改。
3. 完成标准：`python -m pytest tests/<缩写>` 中对应的验收测试由“跳过”变为“通过”，并且 `python -m pytest` 与 `python main.py all --sample` 都通过。
4. 防泄漏：特征只能用起飞前已知的计划信息，或日期严格早于该航班当天的历史结果。任何决定都不能使用测试期（6 月 26–30 日）的数据。
5. 只用 `requirements.txt` 里的库；路径用 `Workspace` 取，不写死。
6. 合成样例（`--sample`）的数字不能写进报告或小结。
7. 实现保持简单，写清楚做了什么假设，让成员本人能看懂并在汇报时讲清楚。

## 开工提示词（成员可直接使用）

> 我是 <缩写>。请阅读 AGENTS.md、docs/team-tasks.md 中我的任务和 docs/contracts.md，然后实现 `<文件>` 里的 `<函数名>`。先读它的文档字符串和 tests/<缩写>/test_acceptance.py 中对应的测试，实现后运行 `python -m pytest tests/<缩写>`，并向我解释实现思路和每一步的理由。
