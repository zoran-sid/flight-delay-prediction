# 协作流程

## 1 分支

| 分支 | 含义 | 写入方式 |
| --- | --- | --- |
| `main` | 可提交的稳定版本 | 只由 ZC 从 `develop` 合并 |
| `develop` | 日常集成，仓库默认分支 | 只合并成员分支的 PR，保持 CI 通过 |
| `<缩写>/<主题>` | 个人工作，如 `lsy/group-rate-baseline` | 从最新 `develop` 创建，PR 到 `develop`，合并后删除 |

## 2 一次完整的工作循环

```bash
git switch develop && git pull --ff-only
git switch -c lsy/group-rate-baseline

# 实现一个待完成函数，直到它的验收测试通过
python -m pytest tests/lsy

# 提交前跑全部测试和样例流水线
python -m pytest
python main.py all --sample

git add -A && git commit -m "feat(models): add group-rate baseline"
git push -u origin lsy/group-rate-baseline
gh pr create --base develop --fill
```

一个 PR 做一件事，通常是一个待完成函数，尽量当天或隔天合并。CI 通过且审阅人看过（或 24 小时无异议）后，作者自己用 merge commit 合并，保留每个人的提交记录。

## 3 怎样不冲突

- 只改自己负责的文件（见 [任务安排](team-tasks.md) 第 2 节和 `.github/CODEOWNERS`）。
- 发现别人模块的问题：开 issue 并 @ 对方，不直接改。
- 共享文件（`config.py`、`schema.py`、`sample.py`、`pipeline.py`、`requirements.txt`）的改动走 [contract PR](contracts.md)。
- `data/flights.parquet` 不要改动；需要调整数据范围时走 contract PR，由 ZC 重新生成。
- `reports/` 下的图表由 ZC 在真实数据上统一重跑后提交，避免每个人各提交一份不同的结果。自己的 `reports/<缩写>/summary.md` 自己提交。
- 个人 Notebook 可以放在 `notebooks/<缩写>/`，提交前清空输出；正式结果必须能由 `python main.py all` 重新生成。

## 4 测试

| 层次 | 位置 | 谁写 |
| --- | --- | --- |
| 单元测试：已实现函数的行为 | `tests/<缩写>/test_*.py` | 模块负责人 |
| 验收测试：待完成函数的完成标准，已写好 | `tests/<缩写>/test_acceptance.py` | ZC 起草，负责人可补充 |
| 全流程与防泄漏 | `tests/integration/` | ZC |

- 单元测试只用 `tests/conftest.py` 提供的小表（`raw_small`、`clean_small`、`features_small`、`predictions_small`），它们来自合成样例，不读真实数据，也不依赖别人的实现。
- 验收测试在函数未实现时显示为“跳过”。不要为了让测试通过去改验收测试里的期望值；觉得期望值有问题，开 issue 讨论。
- 新增功能自己补测试，至少覆盖正常输入、边界和异常输入。

## 5 CI

每次推送到 `main`、`develop` 和每个 PR 都会运行 `.github/workflows/checks.yml`：

| 检查项 | 内容 |
| --- | --- |
| `tests (yht)` … `tests (zc)`、`tests (integration)` | 各模块的测试分项显示，一眼看出是哪个模块出错 |
| `pipeline (sample)` | 用合成样例跑全流程，并校验产物符合契约 |

## 6 提交信息

```text
<type>(<scope>): <summary>
```

`type`：`feat` 新功能、`fix` 修复、`test` 测试、`docs` 文档、`chore` 维护。`scope`：`data`、`eda`、`features`、`models`、`evaluation`、`contract`、`report`。summary 用英文动词开头，不加句号。

## 7 异步沟通

- 进度看 GitHub：每人一个任务 issue，完成一项勾一项；PR 描述里写清楚做了什么。
- 合并了影响别人的 PR 后，在群里发一句“已合入 + PR 链接”。
- 被别人的模块卡住时不要等：骨架的最小版本和合成样例足够继续开发，真实数据上的数字留到上游合入后重跑。

## 8 使用生成式 AI

可以用，但提交的每一行都要自己看懂、自己跑过。用了就在 PR 描述里写一句，并在 [AI 使用记录](ai-usage.md) 里记一行。给 AI 助手的仓库说明在根目录的 `AGENTS.md`。
