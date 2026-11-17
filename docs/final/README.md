# 最终报告与汇报材料

日期：2026-11-17。技术证据及材料已整合，个人审核与实际演练状态见 [审查记录](readiness-audit.md)。材料基于第二轮真实结果，不新增模型搜索。

## 文件

| 文件 | 用途 |
| --- | --- |
| report.docx、report.pdf | 可编辑报告与定版PDF，正文约2400字，另有封面、图表和参考文献 |
| report.md | 报告正文与来源的文本源 |
| presentation.pptx、presentation.pdf | 13页汇报，前10页主讲，后3页备查；6个表格和5个图表为原生可编辑对象，图表附嵌入数据工作簿 |
| speaker_notes.docx、speaker_notes.pdf | 五人讲稿、15题问答及待本人填写的实际演练记录 |
| speaker_notes.md、slides.json | 讲稿与逐页内容源，计划主讲600秒 |
| evidence.json、references.md | 从真实CSV提取的图表数据及引用 |
| content_manifest.json | 输入哈希、技术基线、字数规则及真实审核状态 |
| environment.txt | 本机实际验证的Python环境快照 |
| readiness-audit.md | 评分覆盖、修正、机器验证及未完成的人工验收 |

汇报顺序为TYX、YHT、ZC、LSY、GSB，各计划两分钟。实际朗读计时和问答仍需全组执行。交付/审阅收口顺序为LSY、TYX、YHT、GSB、ZC，最后由LSY复核ZC整合改动。

## 复现代码与结果

仓库包含 data/flights.parquet，原始文件不重新生成。Python 3.10以上，实际环境以environment.txt为准；macOS 的LightGBM还需libomp。以下在仓库根目录执行：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
python main.py all --sample
python main.py check --sample
```

重建真实特征、模型及评价时执行：

```bash
python main.py all
python main.py check
```

`all` 不自动运行LSY固定候选实验、ZC消融、提前量曲线。若需要重建这些已登记证据，使用以下独立入口；这是复现现有方案，不扩展候选或重启搜索：

```bash
python -m flightdelay.models.round2
python main.py audit
python main.py ablation
python main.py leadcurve
```

真实结果写入reports/，样例写入artifacts/sample/。主流程实测约129秒，固定候选入口约95秒，具体耗时依硬件而异。第三轮没有重复这些真实训练，只检查现有哈希、契约、测试和材料。

技术基线6fbbc81，真实计算代码883b256，特征版本round2_raw_context_v1；原始数据、特征、预测哈希见content_manifest.json。稳定数据与运行清单见reports/zc/round2_merge_manifest.json。报告和PPT可直接编辑，相应文本及图表源保留在本目录；重新训练后应由ZC统一核对和更新材料。

## 提交前的本人检查

核对成员姓名/学号是否需按课程平台另补封面，检查全部成员审核与计时记录，演练10分钟主讲及5分钟内问答。仓库目前用成员确认的缩写，不编造真实姓名或学号。资料包同时提供数据、源代码、主要结果、引用与AI说明，未代向课程平台提交。
