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
| 原始数据 | `data/flights.parquet`，在仓库里 | 运行时生成，不落盘 |
| 中间产物 | `artifacts/real/` | `artifacts/sample/` |
| 图表 | `reports/<缩写>/`，提交到仓库 | `artifacts/sample/reports/<缩写>/`，不提交 |

代码里一律用 `ws.clean_path`、`ws.report_dir("gsb")` 等取路径，不写死路径。

## 3 原始表

`data/flights.parquet`：BTS 原始文件有 110 列，这里只保留 `schema.RAW_COLUMNS` 列出的 33 列，列名保持 BTS 原名。一行是一个计划航班，包括取消和改航的航班。时间范围是 2024 年 7 月至 2025 年 6 月，每 4 天取 1 整天的全部航班（抽样方式和理由见 [数据说明](data.md) 第 2 节）。行顺序固定，`flight_id` 就是行号。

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
| `crs_dep_ts` | 日期时间 | 计划起飞时刻（出发地时钟） |
| `crs_arr_ts` | 日期时间 | 计划到达时刻（到达地时钟） |
| `clock_shift_min` | 小数 | 到达地时钟比出发地时钟快多少分钟；把起飞时刻换到到达地时钟时加上它 |
| `crs_elapsed_time` | 小数，可缺失 | 计划飞行时长，分钟 |
| `distance` | 小数 | 英里 |
| `act_dep_ts` | 日期时间 | **事后字段**，实际起飞时刻（出发地时钟） |
| `act_arr_ts` | 日期时间 | **事后字段**，实际到达时刻（到达地时钟） |
| `dep_delay` `taxi_out` `arr_delay` `air_time` | 小数 | **事后字段** |
| `carrier_delay` `weather_delay` `nas_delay` `security_delay` `late_aircraft_delay` | 小数，可缺失 | **事后字段**，延误原因分钟数，仅延误航班有值 |
| `is_delayed` | 0 或 1 | 标签：`arr_delay >= 15` |

`schema.SCHEDULE_COLUMNS` 是计划信息，`schema.OUTCOME_COLUMNS` 是事后字段。时刻都是某个机场的当地时钟，数据里没有时区；两个机场的时刻不能直接比较，要先用 `clock_shift_min` 换到同一个时钟（[数据说明](data.md) 第 7 节）。

## 5 特征表 `features.parquet` 与防泄漏

列为 `flight_id`、`flight_date`、`is_delayed`，其余全部是特征。每个航班一行，行数与清洗表相同。特征必须是数值，不能有缺失或无穷值。

**预测时点 T 是航班计划起飞前 2 小时**（`config.LEAD_MINUTES = 120`，出发机场时钟）。站在 T 这个时刻，哪些事情已经知道，哪些还不知道：

1. 计划信息（`SCHEDULE_COLUMNS`）随时可用，包括其他航班的计划信息。
2. 事后字段只有在**对应的事件已经在 T 之前发生**时才能用：
   - 一个航班的 `dep_delay`、`act_dep_ts`：它实际起飞之后才知道；
   - 一个航班的 `arr_delay`、`act_arr_ts` 和标签：它实际到达之后才知道。
3. “还没发生”本身也是已知信息：T 时上一段还没起飞、已经比计划晚了多少分钟，这是当时看得到的，可以用。
4. 比较时刻时两边必须是同一个机场的时钟。同一出发机场的航班可以直接比；上一段航班的起飞时刻要先加上它的 `clock_shift_min`。

最容易犯的错误：因为数据里“后来”记录了上一段晚到 3 小时，就在它还没到达的时候用了这个数。

检查方式有两层：`validate_features` 拒绝名字是事后字段的列；`tests/integration/test_leakage.py` 把某个时刻之后才发生的起飞和到达全部改掉，要求预测时点不晚于该时刻的航班特征完全不变。修改预测时点（`LEAD_MINUTES`）要走 contract PR。

特征按组实现：每组是一个函数 `f(clean) -> DataFrame`，返回的表与 `clean` 行数、索引相同。`features/build.py` 的 `GROUPS` 列出所有组；每个特征要在 `features/catalog.py` 的 `CATALOG` 登记。

### 5.1 第二轮原始上下文路径（ZC contract PR）

正式 `features` 阶段调用 `observation_context(raw)`，再调用 `build_features(clean, lead_minutes=120, context=context)`。清洗表仍定义预测目标行；原始上下文定义计算特征用的计划与事件供体，二者通过稳定的 `flight_id` 对接。输出仍为同一 20 个特征，不新增下游必需列。

- 上下文成员只按计划日期、合法 hhmm、机场代码和去重计划键确定，不用 `Cancelled`、`Diverted`、标签或最终到达记录来筛选。缺失事件为 NaT，不计为已起飞或已到达。
- 频次编码与缺失计划时长的中位数来自同一抽样日原始计划，不用未来月份或清洗成员集合；中位数也缺失时以 0 表示未知。拥堵按完整当地日期小时分组，保留 2400 和跨午夜到达的日期。
- 由计划飞行时长推算的时差构成每个抽样日的机场图，以整小时取最近值，以记录支持数最大的生成森林推导相对钟，避免孤立错误计划决定大量航班的时钟。每个连通分量独立锚定，优先 ATL；这是逐日相对参考钟，不声称 UTC 或精确还原夏令时切换日内历史。机号相同、原始计划日期相同且同一分量的航段按该参考钟排序，再按严格 `< T` 判断事件；时差与图冲突或缺计划时长的前序不提供来程状态。
- 原始数据没有历史计划/换机快照，也没有取消通知时刻。计划表、实际执飞机号在 T 时可得仍是回溯假设；机场积压把没有已知起飞事件的计划作为未起飞，不能模拟已通知取消的真实队列。按 4 天抽样和同服务日的限制导致午夜前历史、前日来程不完整，不跨缺失日推测航段。
- `build_features(clean)`、`inbound_features(clean)` 等无上下文 API 保留第一轮口径，供历史复现与旧验收使用。正式运行和新实验必须提供 context，不能将旧函数测试通过当成第二轮在线可用性已获证明。

`features_metadata.json` 记录所用路径；`feature_availability.csv` 记录逐项假设和测试。接口影响 YHT 的原始/清洗时钟、LSY 的既有特征产物、TYX/GSB 的指标与解释：合入后须先 `python main.py all` 重建，再使用中间产物。旧参数和第一轮结果通过基线提交 `d18cf3c` 保留。

## 6 切分

`evaluation.split.assign_split(flight_date)` 返回每行属于 `train`、`valid` 还是 `test`，日期在 `config.py`：

| 切分 | 日期 | 用途 |
| --- | --- | --- |
| train | 2024 年 7 月 – 2025 年 4 月 | 训练 |
| valid | 2025 年 5 月 | 调参、选模型、选阈值、校准 |
| test | 2025 年 6 月 | 只用来报告最终结果 |

所有模块都通过这个函数取切分，不各自实现。任何决定（参数、模型、阈值、特征取舍）都不能看测试期的结果。

## 7 模型与预测表 `predictions.parquet`

模型是带 `fit(X, y)` 和 `predict_proba(X)` 的 scikit-learn 估计器，`X` 是特征表的特征列（带列名的 DataFrame）。在 `models/registry.py` 的 `build_models()` 登记后自动参加训练、评价和解释。训练好的模型保存在 `artifacts/<工作区>/models/<模型名>.joblib`，用 `models.store.load_model(ws, name)` 读取。

预测表每行是一个航班在一个模型下的结果，只含验证期和测试期：

| 列 | 说明 |
| --- | --- |
| `flight_id` | 对应清洗表、特征表 |
| `model` | 模型名：`prior`、`hour_rate`、`logreg`、`lgbm`，以及校准版本 `logreg_cal`、`lgbm_cal` |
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
- `config.py` 中的月份、抽样间隔、标签阈值、切分日期、随机种子，以及 `data/flights.parquet` 本身；
- 待完成函数的函数名、参数或返回列（验收测试依赖它们）；
- `requirements.txt` 新增第三方库；
- 预测时点 `LEAD_MINUTES` 和机场近况的时间窗 `STATUS_WINDOW_MINUTES`（第 5 节）。

同一个 PR 里改好所有受影响的代码和测试，保证 CI 通过，并 @ 受影响的成员。24 小时内无人反对即可合并。只新增、不改变已有行为的改动（新特征、新模型、新图表）不需要走这个流程。
