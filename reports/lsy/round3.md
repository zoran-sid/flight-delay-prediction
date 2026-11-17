# LSY 第三轮模型选择、参数对齐与审核材料

## 1. 汇报内容草稿（1–2 页）

### 模型阶梯与正式配置

本模块比较四级模型：`prior` 只使用训练期总体延误率；`hour_rate` 按计划起飞小时统计历史延误率；`logreg` 表示可解释的线性关系；`lgbm` 用树模型学习非线性关系和特征交互。统一原始上下文特征和时间切分下，六月固定报告期的 PR-AUC/ROC-AUC 为：

| 模型 | PR-AUC | ROC-AUC | 口径 |
| --- | ---: | ---: | --- |
| prior | 0.289008 | 0.500000 | `reports/tyx/metrics.csv`，test |
| hour_rate | 0.416976 | 0.685429 | 同上 |
| logreg | 0.580674 | 0.742147 | 同上，正式 C=1 |
| lgbm | 0.688318 | 0.791047 | 同上，正式 400/0.05/127 |

LightGBM 的固定参数为 `n_estimators=400`、`learning_rate=0.05`、`num_leaves=127`，随机种子为 6163。历史调参表中逻辑回归的最优搜索值为 `C=10`，但正式 `registry.py` 保留 `C=1`，因为本轮任务冻结既有模型阶梯，不把历史搜索值误写成当前正式配置。

### 停止搜索与校准

第二轮预登记四个 LightGBM 候选，只用五月验证期选择。当前基线 PR-AUC 为 0.609220，最高候选 `lgbm_leaf255` 为 0.609918，增益 0.000698，小于预先设定的 0.003 投入门槛。因此四个候选均停止，两个历史回溯显示 `not_run_no_eligible_candidate`；这表示按协议停止，不是缺少实验或伪造稳定性结果。第三轮不新增候选、不降低门槛，也不重跑历史回溯。

校准要区分两种口径：正式 `lgbm_cal` 使用完整五月验证期拟合；LSY 分半诊断只用五月前四个抽样日拟合、后四个评价。分半诊断的 raw、isotonic、sigmoid Brier 分别为 0.128769、0.128994、0.128964，没有足够证据替换正式方案。TYX 的 sigmoid 是对概率 logit 的正则逻辑映射；LSY 使用冻结基础模型上的 sklearn sigmoid。类名含 CV 不代表本诊断对校准期做了交叉验证，两者分别记录。

## 2. 约 2 分钟讲稿

我负责模型阶梯、参数选择和校准说明。我们先用 `prior` 和 `hour_rate` 建立不使用机器学习的比较，再加入逻辑回归和 LightGBM。在当前统一的原始上下文特征和时间切分下，六月固定报告期的 PR-AUC 从 0.289 的 prior、0.417 的 hour_rate、0.581 的 logreg 提升到 0.688 的 LightGBM；ROC-AUC 也从 0.500、0.685、0.742 提升到 0.791。正式选择依据五月验证 PR-AUC：LGBM 0.609220，高于 logreg 0.486643、hour_rate 0.301821 与 prior 0.223354；六月只固定报告。

正式 LightGBM 使用 400 棵树、学习率 0.05、127 个叶节点和种子 6163。历史逻辑回归搜索的最优 C=10 只作为历史记录，正式 registry 仍是 C=1，避免把搜索日志和冻结配置混在一起。第二轮预先登记四个 LightGBM 候选，只在五月验证期比较。基线 PR-AUC 是 0.609220，最高候选是 0.609918，只提高 0.000698，低于预先规定的 0.003 门槛，所以没有候选进入历史回溯，也没有为追求结果继续搜索。

最后是校准。正式校准使用完整五月验证期；分半诊断则用五月前四个抽样日拟合、后四个评价。三种方法的 Brier 分数没有显示足以替换正式方案的证据。主要限制是抽样日期有限、六月结果已在第一轮查看，而且特征可用性依赖原始上下文的回溯假设。我的结论是保留冻结的 LightGBM 配置，并如实报告停止搜索和校准诊断结果。

## 3. 三个带依据的问答

### 问题一：为什么最终使用 LightGBM？

答：依据五月验证期 PR-AUC 选择：LightGBM 0.609220，高于 logreg 0.486643、hour_rate 0.301821、prior 0.223354，校准版本不参与选模。依据为 `reports/tyx/metrics.csv` 的 `split=valid`；六月 PR-AUC 0.688318 只作固定报告，不作为选择理由。

### 问题二：为什么最高候选没有采用？

答：五月基线 PR-AUC 为 0.6092195657，最高候选 `lgbm_leaf255` 为 0.6099177456，增益约 0.000698，低于预登记的 0.003 门槛。依据是 `reports/lsy/candidate_validation.csv` 的第 2 行和第 5 行 `pr_auc`、`selection_margin` 列；两个回溯窗口均记录 `not_run_no_eligible_candidate`，所以没有补造稳定性成绩。

### 问题三：校准结果是否证明应更换模型？

答：没有。分半诊断的 Brier 为 raw 0.1287686063、isotonic 0.1289944619、sigmoid 0.1289641409；isotonic 和 sigmoid 都没有优于 raw。依据是 `reports/lsy/calibration_validation.csv` 的 `method`、`brier` 列和 `fit_dates`/`evaluation_dates` 列。正式五月校准与分半诊断用途不同，不能用诊断表替代正式流水线选择。

## 4. 证据索引

| 证据 | 定位 | 关键数字/口径 |
| --- | --- | --- |
| 模型阶梯 | `reports/tyx/metrics.csv`，`model` + `split=test` 行，`pr_auc`/`roc_auc` 列 | prior 0.289008/0.500000；hour_rate 0.416976/0.685429；logreg 0.580674/0.742147；lgbm 0.688318/0.791047 |
| 正式参数 | `flightdelay/models/registry.py:23,26` | LGBM 400/0.05/127；logreg 默认 C=1 |
| 历史搜索 | `reports/lsy/tuning_logreg.csv`、`tuning_lgbm.csv` | 历史 logreg 最优 C=10；历史 LGBM 验证 PR-AUC 0.620690 |
| 当前候选选择 | `reports/lsy/candidate_validation.csv`，`pr_auc`、`selection_margin`、`selection_reason` 列 | 基线 0.6092195657；最高 0.6099177456；增益约 0.000698；门槛 0.003 |
| 回溯状态 | `reports/lsy/temporal_backtest.csv`，`status` 列 | 两个窗口均 `not_run_no_eligible_candidate` |
| 校准诊断 | `reports/lsy/calibration_validation.csv`，`method`、`brier`、日期列 | raw 0.1287686063；isotonic 0.1289944619；sigmoid 0.1289641409 |
| 版本与冻结 | `reports/lsy/round2_manifest.json`、`reports/zc/round2_merge_manifest.json` | 特征版本 `round2_raw_context_v1`；种子 6163；8 线程；测试期未用于选择；整合代码提交 `883b256` |
| 校准实现差异 | `reports/tyx/evaluation_manifest.json` | TYX sigmoid 为正则逻辑映射；与 LSY 冻结模型的 sklearn sigmoid 校准分开记录 |

## 5. 上下游关系、限制与引用

上游是 ZC 统一重建的 20 个原始上下文特征和固定时间切分；本模块负责模型阶梯、候选选择和校准诊断；下游是 TYX 的统一预测、阈值与不确定性评价，最终由 ZC 汇总报告和汇报。任何参数或特征口径改变都应由 ZC 协调，不在本轮个人材料中自行修改。

主要限制是六月结果第一轮已查看，不能称为第二轮全新独立测试；抽样日期有限；原始上下文包含“发布计划可得”和“尾号已知”等回溯假设；校准诊断使用验证数据，不能推断部署收益。引用仅使用仓库中的真实 CSV、manifest、代码和 `docs/round-3-tasks.md`；没有加入天气原因、运营收益或未复跑的外部模型结论。

## 6. AI 用途

AI 用于读取第三轮规则和 Issue、核对真实 CSV/manifest 与代码参数、起草报告和审核材料、运行 `git diff --check` 及检查字数和引用。AI 未修改数据、未新增模型搜索、未代替本人完成人工审核、计时或问答确认。
