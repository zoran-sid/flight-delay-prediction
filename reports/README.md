# reports

每位成员一个目录。

- `*.csv`、`*.png`：由主流程或已登记独立入口在**真实数据**上生成，ZC 统一重跑后提交。不要手工修改，也不要把 `--sample` 的结果放进来。
- `summary.md`：本人撰写，是报告段落和汇报页的底稿。

LSY候选、校准诊断与回溯状态由 `python -m flightdelay.models.round2` 生成；ZC审计、消融与曲线分别用audit、ablation、leadcurve入口。最终报告及汇报见 `docs/final/README.md`。
