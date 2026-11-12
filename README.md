# 航班延误预测

用美国交通统计局（BTS）2025 年 6 月的航班准点数据，预测一个航班到达是否会延误 15 分钟以上。

**问题**：在航班起飞前一天，只凭航班计划（航司、机场、时刻、距离）和此前各天的延误记录，给出该航班的延误概率，供航司运控或出行服务方提前安排改签提醒和人手。

**现状**：骨架已经能从数据到评价跑通全流程。每位成员在自己的模块里实现标了“待完成”的函数，接口、表结构和验收测试都已写好；函数实现后，对应的产出和测试自动生效。

## 快速开始

需要 Python 3.10 或以上。

```bash
git clone https://github.com/zoran-sid/flight-delay-prediction.git
cd flight-delay-prediction
python3 -m venv .venv
source .venv/bin/activate            # Windows：.venv\Scripts\activate
pip install -r requirements.txt

python main.py all --sample          # 用合成样例跑通全流程，约 10 秒
python -m pytest                     # 全部测试；“跳过”的就是还没实现的函数
```

真实数据（约 31 MB，60 万行左右）：

```bash
python main.py download              # 下载到 data/raw/，不进仓库
python main.py all                   # 图表写入 reports/<缩写>/
```

## 常用命令

| 命令 | 作用 |
| --- | --- |
| `python main.py all [--sample]` | 重跑全部阶段 |
| `python main.py <阶段> [--sample]` | 只跑一个阶段：`clean` `eda` `features` `tune` `train` `evaluate` `explain`；缺上游产物时会先补跑 |
| `python main.py check [--sample]` | 检查中间产物是否符合契约 |
| `python -m pytest tests/<缩写>` | 只跑自己模块的测试，如 `tests/tyx` |
| `python -m pytest` | 全部测试 |

`--sample` 使用随机生成的合成数据，结果写入 `artifacts/sample/`，只用于开发和测试，**不能写进报告**。不加 `--sample` 才是真实数据。

## 流水线与分工

```text
BTS 压缩包 ──clean──► 清洗表 ──features──► 特征表 ──train──► 预测表 ──evaluate──► 指标、置信区间、错误分析
  (YHT)               │  (TYX)                │ (LSY)                 (ZC)
                      └──eda──► 延误规律      └──explain──► 模型解释
                         (GSB)                   (GSB)
```

| 成员 | 模块 | 代码 | 测试 | 图表与小结 |
| --- | --- | --- | --- | --- |
| YHT | 数据获取、清洗与质量 | `flightdelay/data/` | `tests/yht/` | `reports/yht/` |
| GSB | 探索分析、统计关联与模型解释 | `flightdelay/eda/` | `tests/gsb/` | `reports/gsb/` |
| TYX | 特征工程与防泄漏 | `flightdelay/features/` | `tests/tyx/` | `reports/tyx/` |
| LSY | 基线、模型、调参与校准 | `flightdelay/models/` | `tests/lsy/` | `reports/lsy/` |
| ZC | 实验设计、评价、错误分析与整合 | `flightdelay/evaluation/`、共享文件、CI | `tests/zc/`、`tests/integration/` | `reports/zc/` |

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
data/raw/  artifacts/   原始数据与中间产物（不进仓库）
```
