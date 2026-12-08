# 与 pdf-paper-parser 的接口（integration.md）

本 Skill 的所有版面信息都来自 `文献提取skill`（`pdf-paper-parser`）。这里是两者之间
唯一的契约面。

## 1. 解析器怎么被找到

`source.find_parser()` 的确定性顺序：

1. `--parser-dir <目录>`（里面必须有 `scripts/parse_pdf.py`）
2. 环境变量 `PAPER_PARSER_DIR`
3. 同级搜索：`文献提取skill`、`pdf-paper-parser`、`paper-parser` 等，以及任何含
   `scripts/parse_pdf.py` 的兄弟目录
4. 随包副本 `vendor/pdf-paper-parser/`
5. 平台技能根：`/app/skills`、`/skills`、`~/.claude/skills` 下一层

找不到就报错并给三种解法，**不会**退回自己解析 PDF。

## 2. 能力探测

`parser_capabilities()` 跑 `parse_pdf.py --help` 与 `--version-check`，得到
`has_pages` / `has_max_pages` / `version`。有 `--pages` 就用页区间；只有 `--max-pages`
时解析到指定末页。版本 JSON 进 `state.json` 与 `result.json`，便于复现时对齐环境。

## 3. 读哪些字段

| 用途 | 字段 |
|-|-|
| 章节骨架 | `sections[]`（`id` / `level` / `title` / `page` / `blocks[]`） |
| 笔记锚点 | `blocks[].id`、`bbox`、`page`、`text`、`type`、`section_id` |
| 图与图内文字 | `figures[]`（`bbox`、`image`、`caption`、`inner_text`） |
| 表格 | `tables[]`（`cells[]`、`markdown`、`caption`） |
| 参考文献 | `references[]`（只校验编号范围） |
| 诚实标注 | `parse_status`、`uncertainties[]`、`page_furniture[]` |

**本 Skill 不写 `parsed.json`，只读。** 解析器升级后只要 `schema_version` 兼容，
本层无需改动（契约：字段只增不改）。

## 4. 状态与退出码

| 解析器 | 含义 | 本 Skill 行为 |
|-|-|-|
| exit 0 `success` | 正常 | 继续 |
| exit 2 `partial` | 部分页无文字层 / 符号丢失 | 继续，把 `uncertainties` 转述进 `caveats` |
| exit 3 `cannot_determine` | 加密 / 全扫描件 | `outline` 失败并透传原因 |
| exit 4 | 输入错误 | 直接失败 |

`sn.py verify` 的退出码：`0` 无 error；`2` 有 error。

## 5. 本 Skill 追加的三件事（解析器不做）

1. **骨架清洗**：解析器的 `sections[]` 会把图内轴标签、句子碎片当标题（本文 3 处），
   本层剔除并给出理由（`references/anchors.md` §2）
2. **字段化**：把章节映射到 purpose/method/result/conclusion，把论文映射到固定卡片字段
3. **锚点核验**：数字对账、引文逐字、章节覆盖、模板泄漏（`references/verification.md`）

## 6. 已知边界（继承自解析器）

- 三栏/混排：解析器按 column-band 处理 1–3 栏；异常时退化为通栏
- 无线框三线表可能漏检 → 表格文字以 `table_text` 出现
- 竖排/旋转页未处理
- `glyph_loss` 只标注不修正（本 Skill 也不猜补，要求写进 `caveats`）
- 图区裁切是页面渲染，矢量图与位图效果相同

## 7. 联调排查顺序

1. `python scripts/sn.py doctor`
2. `work/01_outline/outline.md` —— 骨架对不对、伪标题剔得对不对
3. `work/01_outline/outline.json` 的 `nodes[].block_ids` —— 章节范围
4. `work/05_figures/fig2_anchor_coverage.png` —— 哪些章节还没笔记
5. `work/04_verify/verify.json` —— 剩下的问题属于笔记还是解析
