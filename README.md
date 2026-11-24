# 航班延误预测

用美国交通统计局（BTS）2024 年 7 月至 2025 年 6 月的航班准点数据，在航班计划起飞前 2 小时预测它到达是否会延误 15 分钟以上：用前 10 个月训练，预测 2025 年 6 月的航班。

**问题**：在航班计划起飞前 2 小时，凭航班计划（航司、机场、时刻、距离）和此刻已经发生的事（这架飞机上一段飞得怎么样、出发机场刚才的航班延误得厉害不厉害），给出该航班的延误概率，供航司运控或出行服务方及时安排改签提醒和人手。

**现状**：第二轮五个模块已整合，169 项测试通过、0 项跳过；真实数据主流程、固定候选实验和契约检查通过。有限候选的最大验证增益为 0.000698，低于预定 0.003 门槛，保留现有模型并停止追加搜索。任务依据见 [第二轮任务清单](docs/round-2-tasks.md)。评分和个人交付要求见 [课程对照](docs/rubric-map.md)。

**ZC 第二轮交付**：正式特征从原始计划/事件上下文计算，保留没有最终到达标签的供体；同机航段在推导的共同参考钟上排序。原始计划和实际机号在预测时点可得仍是回溯假设，细则见 [接口约定 §5.1](docs/contracts.md#51-第二轮原始上下文路径zc-contract-pr)。本次真实结果与交接状态见 [第二轮整合记录](docs/integration-round-2.md)，个人工作索引见 [贡献记录](docs/contributions.md)。

**当前任务**：第三轮聚焦最终报告、汇报与个人审核，停止新增模型搜索。五人 Issue、文件范围、验收和排期见 [第三轮任务总表](docs/round-3-tasks.md)；可直接使用 [通用成员提示词](docs/round-3-member-prompt.md)。

**最终材料**：项目报告、可编辑汇报、讲稿与问答见 [docs/final](docs/final/README.md)，评分覆盖及尚待本人完成的验收见 [审查记录](docs/final/readiness-audit.md)。

## 快速开始

需要 Python 3.10 或以上。

```bash
git clone https://github.com/zoran-sid/flight-delay-prediction.git
cd flight-delay-prediction
python3 -m venv .venv
source .venv/bin/activate            # Windows：.venv\Scripts\activate
pip install -r requirements.txt

# macOS 还需要：brew install libomp（LightGBM 依赖它；没装时主力模型 lgbm 会被跳过并提示）

python main.py all --sample          # 用合成样例跑通全流程，耗时依硬件而异
python -m pytest                     # 全部测试
```

真实数据已经在仓库里（`data/flights.parquet`），克隆后直接运行，不需要另外下载：

```bash
python main.py all                   # 耗时与内存依硬件而异；图表写入 reports/<缩写>/
```

## 交互式 Notebook

[航班延误分析 Notebook](notebooks/flight_delay_analysis.ipynb) 展示原始数据规模、清洗与标签核对、一个完整抽样日的特征构造、时间切分、调参结果和提醒门槛。以安装了项目依赖的 Python 内核打开，从仓库根目录或 `notebooks/` 逐格运行。数据处理直接读取真实数据，模型对比读取已保存的实验结果。

## 常用命令

| 命令 | 作用 |
| --- | --- |
| `python main.py all [--sample]` | 重跑全部阶段 |
| `python main.py <阶段> [--sample]` | 只跑一个阶段：`clean` `eda` `features` `tune` `train` `evaluate` `explain`；缺上游产物时会先补跑 |
| `python main.py check [--sample]` | 检查中间产物是否符合契约 |
| `python -m flightdelay.models.round2 [--sample]` | 独立运行第二轮固定候选、停止规则与分半五月校准诊断 |
| `python main.py leadcurve` | 固定参数的提前量曲线，含已起飞参照；实测耗时见 `reports/zc/run_manifest.json` |
| `python main.py audit [--sample]` | 逐项特征可用性与原始供体/时钟审计，不训练模型 |
| `python main.py ablation [--sample]` | 固定参数、行与种子的四组特征消融，全部比较均保留 |
| `python main.py dataset` | 从 BTS 重新下载 12 个月并生成 `data/flights.parquet`（约 355 MB 下载，平时不需要） |
| `python -m pytest tests/<缩写>` | 只跑自己模块的测试，如 `tests/lsy` |
| `python -m pytest` | 全部测试 |

`--sample` 使用随机生成的合成数据，结果写入 `artifacts/sample/`，只用于开发和测试，**不能写进报告**。不加 `--sample` 才是真实数据。

拉取本轮合同变更后，先运行 `python main.py all` 重建已有中间产物，再运行 `audit`、`ablation`、`leadcurve` 和 `check`。`all` 不会自动重跑调参、消融或提前量曲线。预定方案见 `reports/zc/experiment_plan.md`，ZC 消融和提前量的耗时、数据校验和代码版本见 `reports/zc/run_manifest.json`；全组统一重跑见 `reports/zc/round2_merge_manifest.json`，LSY/TYX 输入版本见各自 manifest。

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
