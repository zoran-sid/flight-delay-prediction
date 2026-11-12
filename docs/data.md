# 数据说明

维护：YHT。标了“待补”的部分由 YHT 在真实数据上核实后填写。

## 1 来源

| 项目 | 内容 |
| --- | --- |
| 数据集 | Reporting Carrier On-Time Performance (1987–present) |
| 发布方 | 美国交通部交通统计局（Bureau of Transportation Statistics, BTS），Office of Airline Information |
| 本项目使用 | 2025 年 6 月一个月 |
| 下载地址 | <https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_6.zip>（约 31 MB，文件修改时间 2025-09-11） |
| 字段说明 | <https://www.transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ> |
| 自选字段下载页 | <https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FGJ> |
| 数据库说明 | <https://www.transtats.bts.gov/DatabaseInfo.asp?QO_VQ=EFD> |
| 常见问题 | <https://www.transtats.bts.gov/FAQ.asp> |
| 访问日期 | 2026-11-13 |

`python main.py download` 把压缩包下载到 `data/raw/ontime_2025_6.zip`。原始数据不进仓库。

许可与引用：待补（BTS 是美国联邦政府机构，其统计数据公开发布；请核实 BTS 网站的使用条款，并给出报告中使用的引用格式）。

## 2 一行代表什么

原始表一行是**一个计划执行的国内直飞航段**：某航司某航班号在某一天从出发机场到到达机场的一次飞行，包括被取消和改航的航班。

清洗表只保留有到达记录的航班，所以一行是一个实际到达了计划目的地的航班。

## 3 覆盖范围与代表性

- 只包含向 BTS 报告的航司：占美国国内定期客运收入至少 0.5% 的美国航司。小型航司、外国航司不在其中。
- 只包含美国国内航班，不含国际航班。
- 只有 2025 年 6 月一个月：看不到季节变化，夏季雷雨多，延误率可能高于全年水平。结论不能直接推广到其他月份。

待补：真实数据的航班总数、航司数、机场数；每天的航班量是否完整（见 `reports/yht/daily_coverage.csv`）。

## 4 标签

`is_delayed = 1` 表示到达延误不少于 15 分钟（`ArrDelay >= 15`），与 BTS 的准点定义一致：到达时间比公布时间晚不到 15 分钟算准点。到达时间以飞机到达登机口为准。

取消和改航的航班没有到达延误，不能判断是否“延误”，因此不参与建模。这意味着模型不回答“航班会不会取消”。

待补：取消和改航航班的数量与占比（`status_summary.csv`）；标签与 BTS 自带 `ArrDel15` 的一致性（`label_check.csv`）；延误航班占比。

## 5 字段

清洗表的全部列见 [接口约定](contracts.md) 第 4 节。使用时最重要的区分：

- **起飞前已知**：航司、航班号、飞机注册号、出发和到达机场、计划起飞和到达时刻、计划时长、距离。
- **事后才知道**：实际起飞和到达时刻、起飞和到达延误、滑行时间、空中时间、五类延误原因分钟数。这些不能直接做特征。

时刻是各机场的当地时间，格式为 hhmm；数据中没有时区，跨时区航班的计划到达时刻不能直接减去计划起飞时刻。

## 6 质量

待补（每条给出数字和出处文件）：

- 各列缺失率，哪些缺失是正常的（如延误原因只在延误航班上有值）：`missing_summary.csv`
- 清洗规则及每条影响的行数：`cleaning_log.csv`
- 异常值的处理方式和理由

## 7 隐私与敏感属性

数据不含乘客信息。`tail_number` 标识的是飞机，不是个人。数据中出现的是航司和机场，分析结论可能被读成对某家航司或某个机场的评价；报告里说明延误率差异与航线结构、天气等因素混在一起，不能当作航司优劣的排名。
