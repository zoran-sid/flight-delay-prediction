# LSY 第二轮实验方案

## 目标与基线

主问题仍是计划起飞前 2 小时预测到达延误至少 15 分钟。固定基线为当前 `lgbm`：`n_estimators=400`、`learning_rate=0.05`、`num_leaves=127`；同时保留 `prior`、`hour_rate`、`logreg`、`lgbm` 模型阶梯。第一轮 `logreg` 搜索的最优 `C=10` 只记录在 `reports/lsy/tuning_logreg.csv`，正式 `make_logreg()` 默认值仍为 `C=1`，本轮不把它混入 LGBM 候选搜索，避免改变既有模型阶梯。

## 预登记候选

特征版本固定为现有 20 个数值特征，种子固定为 6163，LightGBM 显式使用 `n_jobs=8`。下面四个组合在真实运行前登记，均与当前 LGBM 至少有一项参数不同：

| 候选 | `num_leaves` | `learning_rate` | `n_estimators` |
| --- | ---: | ---: | ---: |
| `lgbm_leaf63` | 63 | 0.05 | 400 |
| `lgbm_leaf127_slow` | 127 | 0.03 | 600 |
| `lgbm_leaf255` | 255 | 0.05 | 300 |
| `lgbm_leaf127_long` | 127 | 0.025 | 800 |

## 评价协议

主验证固定为训练期不晚于 2025-04、验证期为 2025-05；六月测试期在入口开始即过滤掉。记录 PR-AUC、ROC-AUC、Brier、样本量、训练耗时和种子。候选只有在五月 PR-AUC 比同条件 LGBM 基线至少高 0.003 时才进入历史回溯，最多晋级一个。

晋级候选与重新拟合的基线比较两个回溯窗口：训练截至 2025-02、验证 2025-03；训练截至 2025-03、验证 2025-04。回溯只用于稳定性诊断，不覆盖主配置。总新增搜索最多四个候选、单候选不超过 30 分钟、合计不超过 2 小时，使用固定种子和现有 CPU。

## 校准诊断与停止规则

用训练期拟合基础 LGBM；五月前半抽样日拟合 isotonic/sigmoid 映射，五月后半比较 raw、isotonic、sigmoid 的 PR-AUC、ROC-AUC 和 Brier。校准不重新拟合基础模型，也不使用六月。若无候选达到 0.003 门槛，保留完整候选表和停止理由，不为追求分数追加搜索。

实验入口：

```text
python -m flightdelay.models.round2 --sample
python -m flightdelay.models.round2
```

真实输出由 `Workspace` 写入 `reports/lsy/`；样例输出写入 `artifacts/sample/reports/lsy/`。
