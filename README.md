# 航班延误预测

用美国交通统计局（BTS）2024 年 7 月至 2025 年 6 月的航班准点数据，在航班计划起飞前 2 小时预测它到达是否会延误 15 分钟以上：用前 10 个月训练，预测 2025 年 6 月的航班。

**问题**：在航班计划起飞前 2 小时，凭航班计划（航司、机场、时刻、距离）和此刻已经发生的事（这架飞机上一段飞得怎么样、出发机场刚才的航班延误得厉害不厉害），给出该航班的延误概率，供航司运控或出行服务方及时安排改签提醒和人手。

**现状**：第一轮实现与整合已完成，116 项测试通过、0 项跳过；真实数据全流程可复现。当前进入第二轮，按 [第二轮任务清单](docs/round-2-tasks.md) 完成有限的效果改进、正确性审计、稳定性评价与报告证据。评分和个人交付要求见 [课程对照](docs/rubric-map.md)。

## 快速开始

需要 Python 3.10 或以上。

```bash
git clone https://github.com/zoran-sid/flight-delay-prediction.git
cd flight-delay-prediction
python3 -m venv .venv
source .venv/bin/activate            # Windows：.venv\Scripts\activate
pip install -r requirements.txt

# macOS 还需要：brew install libomp（LightGBM 依赖它；没装时主力模型 lgbm 会被跳过并提示）

python main.py all --sample          # 用合成样例跑通全流程，约 10 秒
python -m pytest                     # 全部测试；“跳过”的就是还没实现的函数
```

真实数据已经在仓库里（`data/flights.parquet`），克隆后直接运行，不需要另外下载：

```bash
python main.py all                   # 约 1 分钟，需要约 4 GB 可用内存；图表写入 reports/<缩写>/
```

## 常用命令

| 命令 | 作用 |
| --- | --- |
| `python main.py all [--sample]` | 重跑全部阶段 |
| `python main.py <阶段> [--sample]` | 只跑一个阶段：`clean` `eda` `features` `tune` `train` `evaluate` `explain`；缺上游产物时会先补跑 |
| `python main.py check [--sample]` | 检查中间产物是否符合契约 |
| `python main.py leadcurve` | 提前量曲线：预测时点从起飞前 6 小时到起飞之后，效果怎样变化（约 1 分钟） |
| `python main.py dataset` | 从 BTS 重新下载 12 个月并生成 `data/flights.parquet`（约 355 MB 下载，平时不需要） |
| `python -m pytest tests/<缩写>` | 只跑自己模块的测试，如 `tests/lsy` |
| `python -m pytest` | 全部测试 |

`--sample` 使用随机生成的合成数据，结果写入 `artifacts/sample/`，只用于开发和测试，**不能写进报告**。不加 `--sample` 才是真实数据。

## 流水线与分工

```text
flights.parquet ─clean─► 清洗表 ──features──► 特征表 ──train──► 预测表 ──evaluate──► 指标、置信区间、错误分析
  (YHT)               │  (ZC)                 │ (LSY)                 (TYX)
                      └──eda──► 延误规律      └──explain──► 模型解释
                         (GSB)                   (GSB)
```

| 成员 | 模块 | 代码 | 测试 | 图表与小结 |
| --- | --- | --- | --- | --- |
| YHT | 数据获取、清洗与质量 | `flightdelay/data/` | `tests/yht/` | `reports/yht/` |
| GSB | 探索分析、统计关联与模型解释 | `flightdelay/eda/` | `tests/gsb/` | `reports/gsb/` |
| ZC | 特征工程与防泄漏；整合 | `flightdelay/features/`、共享文件、CI | `tests/zc/`、`tests/integration/` | `reports/zc/` |
| LSY | 基线、模型、调参与校准 | `flightdelay/models/` | `tests/lsy/` | `reports/lsy/` |
| TYX | 实验设计、评价与错误分析 | `flightdelay/evaluation/` | `tests/tyx/` | `reports/tyx/` |

- 每个人具体做什么、两周的时间安排：[任务安排](docs/team-tasks.md)
- 各阶段交接的表长什么样、怎样避免数据泄漏：[接口约定](docs/contracts.md)
- 分支、提交、PR 的做法：[协作流程](docs/collaboration.md)
- 数据来源、字段和已知局限：[数据说明](docs/data.md)
- 使用生成式 AI 的记录：[AI 使用记录](docs/ai-usage.md)

## 目录

```text
main.py                 命令行入口
flightdelay/
  config.py             数据月份、标签阈值、切分日期、路径（共享）
  schema.py             三张交接表的列和校验函数（共享）
  sample.py             合成样例（共享）
  pipeline.py           阶段顺序（共享）
  data/ eda/ features/ models/ evaluation/    五位成员各自的模块
tests/<缩写>/            各模块的单元测试与验收测试
tests/integration/      全流程测试与防泄漏测试
reports/<缩写>/          真实数据产出的图表，以及每人的 summary.md
docs/                   任务、约定与数据说明
data/flights.parquet    真实数据：12 个月中每 4 天取 1 整天的全部航班
data/raw/  artifacts/   BTS 原始压缩包与中间产物（不进仓库）
```
