# 实跑报告：文献总结与结构化笔记（paper-notes v1.0.0）

- 论文：`s41467-025-56812-y.pdf`（Nature Communications 2025, 16:1728），**全 14 页**
- 解析：`文献提取skill` / `pdf-paper-parser` `column-band-v1`，`parse_status=success`
- 运行：`python _rerun.py`（清派生文件、保留 `notes.jsonl` 后整链重跑，2.01 s）
- 产物：`demo/result.json`、`demo/03_render/`、`demo/04_verify/`、`demo/figures/`

## 1. 跑出来的数字

| 项 | 值 |
|-|-|
| 章节节点 | 25（含 Abstract、4 个 Results 子节、Discussion、8 个 Methods 子节、数据/代码可用性等） |
| 伪标题剔除 | **3**（两处图纵轴标签 `Background + 3×S.D.`、一句以小写开头的句子碎片） |
| 笔记条数 | **63**（章节 52 / 卡片 11 字段 / 知识点 10 → 按 kind 计：section 42、card 11、knowledge 10） |
| 锚点总数 | 101 |
| 核验 | **error 0，warn 0** |
| 数字落地率 | **1.00**（笔记里每个数字都能在所引原文找到） |
| 引文逐字率 | **1.00**（1 条带「」引文，逐字命中） |
| 章节覆盖率 | **0.80**（20/25；未覆盖的是标题块、两个 0 字符的父节点、Use of LLM/Reporting summary 等极短项） |
| 卡片必填字段 | 6/6 齐全 |

## 2. 这个 Skill 在解析结果上补了什么

1. **骨架清洗**：解析器把图内纵轴标签 `Background + 3×S.D. (PBS)`、句子碎片
   `integrate new data modalities, such as Raman spectroscopy52` 也当成章节。本层按
   "图内标签形态 / 小写开头 / 长句以文献编号结尾 / 极短且在图区 bbox 内"四条判据剔除，
   每条都写明理由，列在 `demo/01_outline/outline.md` 与 `result.json.evidence.rejected_headings`。
   这里刻意给 bbox 判据加了"极短（≤120 字符）"的限制——本文的 `Discussion` 整节都落在
   一个整页图区的 bbox 里，只用 bbox 判定会把整节删掉（第一版就删错过一次）。
2. **字段化**：章节 → purpose / method / result / conclusion；论文 → 11 个固定卡片字段
   （研究问题、数据、方法、条件、主要发现、局限、**前提**、新颖性、指标、基线、材料问题）。
3. **锚点核验**：把"看起来像笔记"和"能被核对"分开——
   `numbers_grounded` 要求笔记里每个数字都出现在所引块原文里；`quotes_verbatim` 要求
   「」引文是原文子串；`no_template_leak` 要求章节 ref 属于本文；`uncertainty_echo`
   要求把解析器的不确定项写进 `caveats`。

## 3. 四处"假装得过去"的写法是怎么被挡住的

| 写法 | 检查 | 结果 |
|-|-|-|
| "检出限约十几纳米"（不带原文数字） | `numbers_grounded` | 笔记里没有数字 → 不判错，但读者无法核对；本作品的写法一律带原文数字 |
| 把 30 nm 写成 25 nm | `numbers_grounded` | error：25 不在 `p0b7` 原文 |
| 「EVs 占 0.002%」但改写成"约 0.01%" | `numbers_grounded` | error |
| 写「In contrast to the median…」但改了词序 | `quotes_verbatim` | error：不是逐字子串 |
| 套模板写 "Methods: …" 而本文该节叫别的名字 | `no_template_leak` | error：ref 不在本文骨架 |
| 解析器报了符号损坏却不提 | `uncertainty_echo` | warn（本作品写进了 `caveats`） |
| 前提字段写成结论的复述 | `preconditions_hedged` | warn：锚点里没有 only/when/if/require |

## 4. 图

![骨架](demo/figures/fig1_section_map.png)

上图：每个章节一条，长度 = 正文篇幅，颜色 = 角色；底部列出被剔除的伪标题与理由。
一眼能看出这篇论文的论证重心在四个 Results 子节（7.2k–8.0k 字符），Methods 则碎成 8 个子节。

![覆盖](demo/figures/fig2_anchor_coverage.png)

上图：每节的"篇幅 vs 笔记数 vs 锚点数"。红框 = 有正文却没笔记的缺口（本次为空）。

![版面](demo/figures/page3_sections.png)

上图：把章节块直接画在页面渲染图上，证明骨架指向的是真实版面区域（不是猜的）。

## 5. 与赛题四项要求的对应

| 赛题要求 | 本作品的做法 | 证据文件 |
|-|-|-|
| **对得上**（骨架与论文一致，不套模板） | 骨架来自解析器 `sections[]`，再剔除 3 个伪标题；`no_template_leak` 禁止出现本文没有的章节 | `01_outline/outline.md`、`result.json.evidence.rejected_headings` |
| **留得住**（研究问题/数据/方法/条件/发现/局限，尤其前提） | 11 个固定卡片字段 + 每节 4 个字段；`preconditions` 单列并要求锚点带条件性措辞 | `03_render/card.md`、`04_verify/verify.json` |
| **找得回**（指回章节/段落/页码/图表） | 每条笔记带 `p<页>b<块>` 锚点，共 101 个；可回查 bbox 与页码；`anchors_exist`/`anchor_page` 双重校验 | `03_render/anchors.csv`、`03_render/notes.json` |
| **用得上**（可检索、可比较、可继续加工） | `notes.html` 单文件可离线搜索（按内容/锚点/类型/章节过滤）；卡片字段固定 → 多篇可并排；`notes.json` 供二次加工 | `03_render/notes.html`、`03_render/notes.json` |

## 6. 复现

```bash
python scripts/sn.py doctor
python scripts/sn.py outline --pdf s41467-025-56812-y.pdf --work work   # 或 --parsed <parsed.json>
python scripts/sn.py plan    --work work
#   写 demo/02_notes/notes.jsonl（本目录 demo/02_notes/notes.jsonl 即本次产物）
python scripts/sn.py verify  --work work --notes demo/02_notes/notes.jsonl
python scripts/sn.py render  --work work --notes demo/02_notes/notes.jsonl
python scripts/sn.py qc      --work work --notes demo/02_notes/notes.jsonl --pdf s41467-025-56812-y.pdf
python scripts/sn.py report  --work work --notes demo/02_notes/notes.jsonl
```

`python _rerun.py` 一次性跑完上面全部（2 秒，不含阅读与写笔记）。

## 7. 已知限制

- 版面质量上限 = 解析器的上限（三栏、旋转页、无线框三线表见 `references/integration.md` §6）
- 笔记正文由模型撰写：本 Skill 保证"可回查、数字可对账"，不保证"文采"
- 图内文字不进入笔记（解析器放在 `figures[].inner_text`）
- 参考文献只校验编号范围，不解析条目
- 章节覆盖率 0.80：未覆盖的是标题块、0 字符父节点与极短的后置栏目；这是取舍，不是漏项
