# 接口约定

维护：ZC。这里写的是**模块之间**交接的东西；模块内部怎么实现由负责人决定。代码中的权威定义在 `flightdelay/schema.py` 和 `flightdelay/config.py`，本文件是它们的说明。

## 1 流水线

```text
原始表 ─clean→ 清洗表 ─features→ 特征表 ─train→ 预测表 + 模型文件 ─evaluate→ 指标
                  └─eda→ 图表                     └─explain→ 置换重要性
```

每个阶段的入口是对应包里的 `run(ws)`（如 `flightdelay/features/run.py`）。阶段只通过文件交接，写文件前用 `schema.validate_*` 校验。`python main.py check` 可随时检查已有产物。

## 2 工作区

`Workspace` 决定文件读写的位置：

| | 真实数据（默认） | 合成样例（`--sample`） |
| --- | --- | --- |
| 原始数据 | `data/raw/ontime_<月份>.zip` | 运行时生成，不落盘 |
| 中间产物 | `artifacts/real/` | `artifacts/sample/` |
| 图表 | `reports/<缩写>/`，提交到仓库 | `artifacts/sample/reports/<缩写>/`，不提交 |

代码里一律用 `ws.clean_path`、`ws.report_dir("gsb")` 等取路径，不写死路径。

## 3 原始表

BTS 每月一个压缩包，110 列，只读取 `schema.RAW_COLUMNS` 列出的 33 列，列名保持 BTS 原名。一行是一个计划航班，包括取消和改航的航班。

## 4 清洗表 `clean.parquet`

一行是一个**有到达记录**的航班（取消、改航的航班没有标签，不在表中）。

| 列 | 类型 | 说明 |
| --- | --- | --- |
| `flight_id` | 整数，唯一 | 该航班在原始表中的行号，重跑不变；各表用它对接 |
| `flight_date` | 日期 | 计划起飞日（出发地当地日期） |
| `day_of_week` | 整数 | 1 = 周一 … 7 = 周日 |
| `carrier` | 文本 | 报告航司代码 |
| `tail_number` | 文本，可缺失 | 飞机注册号 |
| `flight_number` | 整数 | 航班号 |
| `origin` `dest` | 文本 | 出发、到达机场三字码 |
| `origin_state` `dest_state` | 文本 | 州代码 |
| `crs_dep_time` `crs_arr_time` | 整数 | 计划起飞、到达时刻，当地时间 hhmm |
| `crs_dep_ts` | 日期时间 | 计划起飞时刻（出发地当地时间） |
| `crs_elapsed_time` | 小数，可缺失 | 计划飞行时长，分钟 |
| `distance` | 小数 | 英里 |
| `dep_delay` `taxi_out` `arr_delay` `air_time` | 小数 | **事后字段** |
| `carrier_delay` `weather_delay` `nas_delay` `security_delay` `late_aircraft_delay` | 小数，可缺失 | **事后字段**，延误原因分钟数，仅延误航班有值 |
| `is_delayed` | 0 或 1 | 标签：`arr_delay >= 15` |

`schema.SCHEDULE_COLUMNS` 是起飞前已知的列，`schema.OUTCOME_COLUMNS` 是事后字段。

## 5 特征表 `features.parquet` 与防泄漏

列为 `flight_id`、`flight_date`、`is_delayed`，其余全部是特征。每个航班一行，行数与清洗表相同。特征必须是数值，不能有缺失或无穷值。

**预测时点是航班当天之前。** 由此得到两条规则：

1. 计划信息（`SCHEDULE_COLUMNS`）可以直接用，包括同一天其他航班的计划信息。
2. 事后字段和标签不能直接做特征。要用只能做成历史统计，并且**只用 `flight_date` 严格早于该航班当天的航班**。同一天更早起飞的航班也不能用。

检查方式有两层：`validate_features` 拒绝名字是事后字段的列；`tests/integration/test_leakage.py` 把某天及之后所有航班的结果改掉，要求这一天及之前的特征完全不变。想使用当天更早航班的结果（例如上一段的实际延误），需要先走 contract PR 改预测时点。

特征按组实现：每组是一个函数 `f(clean) -> DataFrame`，返回的表与 `clean` 行数、索引相同。`features/build.py` 的 `GROUPS` 列出所有组；每个特征要在 `features/catalog.py` 的 `CATALOG` 登记。

## 6 切分

`evaluation.split.assign_split(flight_date)` 返回每行属于 `train`、`valid` 还是 `test`，日期在 `config.py`：

| 切分 | 日期 | 用途 |
| --- | --- | --- |
| train | 6 月 1–20 日 | 训练 |
| valid | 6 月 21–25 日 | 调参、选模型、选阈值、校准 |
| test | 6 月 26–30 日 | 只用来报告最终结果 |

所有模块都通过这个函数取切分，不各自实现。任何决定（参数、模型、阈值、特征取舍）都不能看测试期的结果。

## 7 模型与预测表 `predictions.parquet`

模型是带 `fit(X, y)` 和 `predict_proba(X)` 的 scikit-learn 估计器，`X` 是特征表的特征列（带列名的 DataFrame）。在 `models/registry.py` 的 `build_models()` 登记后自动参加训练、评价和解释。训练好的模型保存在 `artifacts/<工作区>/models/<模型名>.joblib`，用 `models.store.load_model(ws, name)` 读取。

预测表每行是一个航班在一个模型下的结果，只含验证期和测试期：

| 列 | 说明 |
| --- | --- |
| `flight_id` | 对应清洗表、特征表 |
| `model` | 模型名，如 `prior`、`hour_rate`、`logreg`、`logreg_cal`、`hgb` |
| `split` | `valid` 或 `test` |
| `y_true` | 实际是否延误 |
| `y_prob` | 预测的延误概率，0 到 1 |

`(flight_id, model, split)` 唯一。名字以 `_cal` 结尾的是在验证期校准过的版本，它在验证期的指标偏乐观，选模型时不参与比较。

## 8 图表

- 写入 `ws.report_dir("<缩写>")`，文件名用小写英文和下划线。
- 画图用 `flightdelay/plotting.py` 的 `new_figure`、`save_figure` 和 `COLORS`，全组样式一致。图中文字用英文，避免缺中文字体。
- 报告和汇报只引用真实数据的图表（`reports/`），不引用合成样例的结果。

## 9 修改约定的流程（contract PR）

下面这些改动会影响别人，单独开 PR，标题用 `feat(contract): ...`，在描述里写清楚改了什么、谁受影响：

- `schema.py` 中表的列、类型、校验规则；
- `config.py` 中的月份、标签阈值、切分日期、随机种子；
- 待完成函数的函数名、参数或返回列（验收测试依赖它们）；
- `requirements.txt` 新增第三方库；
- 预测时点（第 5 节）。

同一个 PR 里改好所有受影响的代码和测试，保证 CI 通过，并 @ 受影响的成员。24 小时内无人反对即可合并。只新增、不改变已有行为的改动（新特征、新模型、新图表）不需要走这个流程。
