---
name: paper-notes
version: 1.0.0
description: Turn a parsed research paper PDF into reviewable structured notes — a section skeleton built from the paper's own headings (not a generic template), one atomic note per field with a parser block id as its anchor, and a fixed-field paper card for comparing papers side by side. Every note's numbers and quotes are checked against the text it cites; unsupported claims fail instead of being smoothed over. Performs no layout analysis — reading order, section tree, figures and references come from pdf-paper-parser, which must be installed alongside. Use for summarising a paper, building a paper card, extracting section-by-section notes or knowledge points, or checking whether a note is actually supported by the原文.
---

# 文献总结与结构化笔记（paper-notes）

把一篇真实论文变成**可核对**的笔记：骨架取自论文自己的章节，每条笔记是一个原子条目并
带解析器块号（`p<页>b<块>`），卡片字段跨论文可比；笔记里出现的数字与引文必须能在所引
原文里找到，找不到就是 error，而不是含糊过去。

```
PDF ──pdf-paper-parser──> parsed.json ──paper-notes──> 骨架 / 笔记 / 卡片 / 核验
        ↑ 唯一版面真相                                 ↑ 只做笔记层的事
```

**只有一层解析。** 章节切分、阅读顺序、图表与参考文献都在解析器里；本 Skill 不重复实现
版面算法，因此不会出现"两套章节树打架"。

## 何时用 / 何时不用

用：

- 给一篇论文 PDF（或已解析的 `parsed.json`），要"总结 + 结构化笔记 + 论文卡片"
- 要在已有笔记上做"这条结论到底有没有原文支撑"的核验
- 要把多篇论文放在同一组字段上比较（卡片字段固定）

不用：

- 只要一句话结论 → 直接读摘要即可，不必走整套流程
- 扫描件且环境无 OCR → 解析器会返回 `needs_ocr`，本 Skill 只能标"不可读"
- 需要图表数值复现 → 那是复现类任务，不是笔记

## 环境

- Python 3.9+（验证 3.13.9）
- **pdf-paper-parser 必须可见**：`--parser-dir` > `PAPER_PARSER_DIR` > 同级目录
  （`文献提取skill` / `pdf-paper-parser` / 任何含 `scripts/parse_pdf.py` 的兄弟目录）
  > 随包 `vendor/pdf-paper-parser` > 平台技能根
- 解析器需要 PyMuPDF；质检的版面取证图复用它；Pillow 仅用于画图

```bash
python scripts/sn.py doctor
```

## 五步流程

```bash
S=scripts/sn.py

# 1) 解析 + 重建章节骨架（会剔除图内标签等伪标题，并给出剔除理由）
python $S outline --pdf paper.pdf --work work
#    已有解析结果：python $S outline --parsed out/paper.parsed.json --work work

# 2) 生成笔记请求：逐章节 + 论文卡片（每条请求自带该章节的候选锚点）
python $S plan --work work

# 3) 按 work/02_notes/plan.jsonl 写 work/02_notes/notes.jsonl
#    {"id":"n006","kind":"section","ref":"sec-2","field":"method","text":"…","anchors":["p1b16"]}

# 4) 核验（error 退出码 2）
python $S verify --work work --notes work/02_notes/notes.jsonl

# 5) 渲染 + 取证图 + 结构化结果
python $S render --work work --notes work/02_notes/notes.jsonl
python $S qc     --work work --notes work/02_notes/notes.jsonl --pdf paper.pdf
python $S report --work work --notes work/02_notes/notes.jsonl
```

平台用法（`/input/case.json` → `/app/output/result.json`）：

```bash
python $S case prepare  --case /input/case.json --work /app/work --out /app/output
#   … 写 /app/work/02_notes/notes.jsonl …
python $S case finalize --case /input/case.json --work /app/work --out /app/output
```

## 笔记契约

一行 = 一条笔记，四种 kind：

| kind | ref 指向 | 用途 |
|-|-|-|
| `section` | 章节 id（`sec-2`） | 该章节的 purpose / method / result / conclusion |
| `card` | 卡片字段名（`preconditions`） | 跨论文可比的固定字段 |
| `knowledge` | 自定义键（`k-dnm`） | 术语、变量、指标、方法、论断 |

```json
{"id":"n016","kind":"section","ref":"sec-4","field":"result",
 "text":"110 nm 微球逐级稀释，检出数与稀释倍率成线性，可检出浓度至少 2.82 × 10^3 颗粒/mL。",
 "anchors":["p4b50"],"verify":"auto"}
```

`anchors` 只能取解析器块号；`verify` 为 `auto`（脚本可判定）或 `human`（必须人工确认）。

## 核验口径

| 检查 | 级别 | 判据 |
|-|-|-|
| `anchors_exist` | error | 锚点必须是 `parsed.json` 里真实存在的块号 |
| `anchor_page` | error | 笔记若声明页码，必须与锚点所在页一致 |
| `numbers_grounded` | error | 笔记里的每个数字都要在所引锚点原文中出现（`10^3`、`10³`、`103` 视为同一写法；`CD9`、`Alexa488` 这类标识符不计） |
| `quotes_verbatim` | error | 「」内的引文必须是锚点原文的逐字子串 |
| `section_coverage` | error / warn | 有实质正文的章节不能没有笔记 |
| `card_completeness` | error / warn | 必填字段缺失 → error；`not_reported` 无候选 → warn |
| `knowledge_dedupe` | error / warn | 同一术语两条笔记 → error；内容近重复 → warn |
| `reference_integrity` | warn | 笔记里的 `[n]` 不能超过参考文献条数 |
| `uncertainty_echo` | warn | 解析器的不确定项必须在 `caveats` 里被转述 |
| `no_template_leak` | error | 章节笔记的 ref 必须是本文真实章节（防套模板） |
| `preconditions_hedged` | warn | "让结论成立的前提"必须指向带 only/when/if/require 等条件性措辞的原文 |

## 角色策略（不同章节，检查强度不同）

| 章节角色 | 期望字段 | 覆盖要求 |
|-|-|-|
| `abstract` | purpose / method / result / conclusion | 必须有 |
| `results` 及其子节 | purpose / method / result / conclusion | ≥300 字符必须有 |
| `discussion` | result / conclusion | ≥300 字符必须有 |
| `methods` 及其子节 | method | 子节 ≥800 字符建议有 |
| 数据/代码可用性、利益冲突、致谢 | result（登记式） | 可选 |
| `references` | 只登记存在，不逐条解析 | 可选 |
| `title` | 不要求 | 前置信息不算章节 |

## 异常处理

| 情形 | 行为 |
|-|-|
| 找不到解析器 | 报错并给三种解法（`--parser-dir` / 环境变量 / `--parsed`），不退回自己解析 |
| 解析器返回 `needs_ocr` / 加密 | 透传原因，不产出编造内容 |
| 章节树里有伪标题（图轴标签、句子碎片） | 剔除并写明理由，列在 `outline.md` 与 `result.json.evidence.rejected_headings` |
| 解析器报符号丢失 | 必须写进 `caveats`（`uncertainty_echo` 会查） |
| 某字段材料里没有 | 写 `not_reported` 并给 `candidates`，不要用常识补 |
| 笔记里的数字找不到出处 | 判 error，必须改笔记或改锚点 |

## 交付前自查

- [ ] `sn.py doctor` 全 ok
- [ ] `outline.md` 的骨架与论文目录一致；被剔除的伪标题理由说得通
- [ ] 每条笔记都能用锚点在 `parsed.json.blocks[]` 找到原文
- [ ] `verify` 退出码 0；`number_grounding = 1.0`
- [ ] `card.md` 的 `preconditions` 写的是条件，不是重复结论
- [ ] `caveats` 已转述解析器的 uncertainties
- [ ] `fig2_anchor_coverage.png` 没有红框（无"有正文却没笔记"的章节）

## 内附资源

```
SKILL.md                    本说明
scripts/sn.py               入口：outline / plan / verify / render / qc / report / case / doctor
scripts/snlib/source.py     与解析器的唯一接口（定位、能力探测、调用、读取）
scripts/snlib/outline.py    章节骨架重建 + 伪标题剔除（含理由）
scripts/snlib/notes.py      笔记契约与加载
scripts/snlib/verify.py     11 类核验
scripts/snlib/render.py     notes.md / card.md / notes.html / anchors.csv / notes.json
scripts/snlib/qc.py         骨架图 / 覆盖图 / 版面取证图
assets/field_schema.json    卡片字段字典（required / verify / hint）
vendor/pdf-paper-parser/    解析器固定副本（仅运行所需文件；外部安装优先）
references/                 接口契约、锚点规范、字段字典
examples/                   最小输入 + 示意输出（示例）
GITHUB_URL.txt              作品公开链接
```

## 已知边界

- 不解析 PDF：章节与图表质量的上限由解析器决定
- 段落跨栏时解析器可能保留两块；本 Skill 的笔记按章节聚合，不重切段
- 图内文字不进笔记（解析器放在 `figures[].inner_text`）
- 参考文献只校验编号，不解析条目
- 笔记正文由调用方模型撰写：本 Skill 保证"可回查、数字可对账"，不保证"文采"
