# paper-notes

**把一篇科研论文 PDF 变成可复核的结构化笔记**：骨架取自论文自己的章节，每条笔记是一个
原子条目并带解析器块号（`p<页>b<块>`），论文卡片用固定字段便于跨论文比较；笔记里的数字
与引文必须能在所引原文里找到，找不到就判 error。

对应赛题：[阅读10｜文献总结与结构化笔记](https://play.bohrium.com/challenge/product-arena-06-6d8cf72b)
（提交记录与格式约束见 [SUBMISSION_RECORD.md](SUBMISSION_RECORD.md)）。

```
PDF ──pdf-paper-parser──> parsed.json ──paper-notes──> 骨架 / 笔记 / 卡片 / 核验
        ↑ 唯一版面真相                                 ↑ 只做笔记层的事
```

只有**一层**解析：章节切分、阅读顺序、图表与参考文献都在解析器里；本 Skill 不重复实现
版面算法，因此不会出现"两套章节树打架"。

## 能做什么

| 需求 | 产物 |
|-|-|
| 精读一篇论文 | `notes.md`：按论文真实章节逐节写 目的/方法/结果/结论，每条带 `[p2·b26]` 锚点 |
| 多篇横向比较 | `card.md`：11 个固定字段（研究问题/数据/方法/条件/发现/局限/**前提**/新颖性/指标/基线/材料问题） |
| 离线检索 | `notes.html`：单文件，可按内容、类型、章节、锚点搜索 |
| 审别人的摘要 | `sn.py verify`：编造数字 → error；假引文 → error；套模板章节 → error |
| 二次加工 | `notes.json` / `anchors.csv` |

## 安装

```bash
git clone https://github.com/conglei0613/paper-notes.git ~/.claude/skills/paper-notes
```

依赖：Python 3.9+（验证 3.13.9）、PyMuPDF（解析器与版面取证图）、Pillow（画图）。
解析器 `pdf-paper-parser` 已随包放在 `vendor/pdf-paper-parser`；外部装了优先用外部
（查找顺序 `--parser-dir` > `PAPER_PARSER_DIR` > 同级目录 > `vendor/` > 平台技能根）。

```bash
python scripts/sn.py doctor
```

## 五步

```bash
S=scripts/sn.py
python $S outline --pdf paper.pdf --work work      # 或 --parsed x.parsed.json
python $S plan    --work work                      # 生成逐章节 + 卡片请求
#   按 work/02_notes/plan.jsonl 写 work/02_notes/notes.jsonl
python $S verify  --work work --notes work/02_notes/notes.jsonl   # error 退出码 2
python $S render  --work work --notes work/02_notes/notes.jsonl
python $S qc      --work work --notes work/02_notes/notes.jsonl --pdf paper.pdf
python $S report  --work work --notes work/02_notes/notes.jsonl
```

平台用法（`/input/case.json` → `/app/output/result.json`）：

```bash
python $S case prepare  --case /input/case.json --work /app/work --out /app/output
python $S case finalize --case /input/case.json --work /app/work --out /app/output
```

## 笔记契约

```json
{"id":"n016","kind":"section","ref":"sec-4","field":"result",
 "text":"110 nm 微球逐级稀释，检出数与稀释倍率成线性，可检出浓度至少 2.82 × 10^3 颗粒/mL。",
 "anchors":["p4b50"],"verify":"auto"}
```

`kind` 为 `section`（章节笔记）/ `card`（卡片字段）/ `knowledge`（知识点）；
`anchors` 只能取解析器块号。

## 核验（11 类，error 会挡住错误）

| 检查 | 级别 | 判据 |
|-|-|-|
| `anchors_exist` | error | 锚点必须是真实块号 |
| `anchor_page` | error | 声明页码须与锚点一致 |
| `numbers_grounded` | error | 笔记里每个数字都要在所引原文出现（`10^3`≡`10³`≡`103`；`CD9` 这类标识符不计） |
| `quotes_verbatim` | error | 「」引文必须是原文逐字子串 |
| `section_coverage` | error/warn | 有实质正文的章节不能没有笔记 |
| `card_completeness` | error/warn | 必填字段缺失 → error |
| `knowledge_dedupe` | error/warn | 一术语一条 |
| `reference_integrity` | warn | `[n]` 不超参考文献条数 |
| `uncertainty_echo` | warn | 解析器的符号丢失等问题必须转述 |
| `no_template_leak` | error | 章节 ref 必须属于本文（防套模板） |
| `preconditions_hedged` | warn | "前提"必须指向带 only/when/if 等措辞的原文 |

## 实跑

[demo/](demo/) 是一次真实运行（Nature Communications 2025, 16:1728，全 14 页）：

| 项 | 值 |
|-|-|
| 章节节点 | 25（含 7 个粗体行内小标题被提升为小节） |
| 伪标题剔除 | 3 |
| 笔记 | 63 条，锚点 101 个 |
| 核验 | error **0**，warn **0** |
| 数字落地率 | **1.00** |
| 章节覆盖率 | 0.80（未覆盖：标题块、0 字符父节点、极短后置栏目） |
| 整链耗时 | 1.77 s（不含写笔记） |

![章节骨架](demo/figures/fig1_section_map.png)

完整报告见 [REPORT.md](REPORT.md)。

## 赛题提交记录

| 赛题 | attempt | 通道 | 分数 |
|-|-|-|-|
| 阅读10｜文献总结与结构化笔记（`product-arena-06-6d8cf72b`） | **150514** | `playground submit` + Harbor 回放 | **73.0 / 100**（`harbor_reward 0.73`，`execStatus: completed`） |

提交包根目录（34 个文本文件 / 331 KB，全 ASCII 文件名，无 `.tsv` / `.jsonl` / 二进制）：

```
SKILL.md           技能本体（平台会装到 /app/submission）
SUBMISSION.md      好任务 / 好作品 / 好效果
GITHUB_URL.txt     本仓库地址
RUN_REPORT.md      实跑报告（两次运行的数据）
scripts/  references/  assets/  examples/  vendor/pdf-paper-parser/
results/           notes.md  card.md  notes.json  anchors.csv  outline.md
                   verify.json  findings.csv  result.json
```

提交前踩过的格式约束（记下来免得下次再踩）：

| 约束 | 报错 | 处置 |
|-|-|-|
| 扩展名白名单 | `unsupported Skill resource: *.tsv` / `*.jsonl` | 术语表用 `.csv`、译文表用 `.json` |
| 顶层必须有 SKILL.md | `outputs/ 缺少顶层 SKILL.md 文件` | 技能本体与产物放同一个根目录 |
| 文件名只用 ASCII | `skill member must exist exactly once: …/实跑报告.md` | 改名 `RUN_REPORT.md` |
| 轨迹必须真实 | — | 用本机 DeepSeek Harness 原生 session 解压后转 conversation JSONL，`playground trace validate` 通过才提交 |

## 边界

- 不解析 PDF：章节与图表质量的上限由 `pdf-paper-parser` 决定
- 图内文字不进笔记（解析器放在 `figures[].inner_text`）
- 参考文献只校验编号，不解析条目
- 笔记正文由调用方模型撰写：本 Skill 保证"可回查、数字可对账"，不保证"文采"

## 许可

未声明许可证；用于研究与教学请注明出处。
