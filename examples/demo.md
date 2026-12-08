# 最小调用示例（demo.md）

> 本文是**示例**，用于说明接口与流程；下面的输出片段摘自本目录 `work/` 的真实运行
> （Nature Communications 2025, 16:1728），但**不是**任何正式评测案卷的结果。

## 1. 输入

`examples/case_demo.json`

```json
{
  "case_id": "demo-001",
  "task": "读所给论文，产出与章节对齐的结构化笔记与论文卡片，并给出锚点核验记录。",
  "pdf": "paper.pdf",
  "scope": "full paper"
}
```

依赖：`pdf-paper-parser`（文献提取skill）与 `paper.pdf` 同机可见。

```bash
python scripts/sn.py doctor
# [ok] 解析器: …/文献提取skill        定位: sibling search
# [ok] PyMuPDF / CJK 字体 / 字段字典
```

## 2. 调用

```bash
python scripts/sn.py outline --pdf paper.pdf --work work     # 骨架（含伪标题剔除）
python scripts/sn.py plan    --work work                     # 逐章节 + 卡片请求
#   写 work/02_notes/notes.jsonl
python scripts/sn.py verify  --work work --notes work/02_notes/notes.jsonl
python scripts/sn.py render  --work work --notes work/02_notes/notes.jsonl
python scripts/sn.py qc      --work work --notes work/02_notes/notes.jsonl --pdf paper.pdf
python scripts/sn.py report  --work work --notes work/02_notes/notes.jsonl
```

## 3. 示意输出（节选，示例）

骨架（`work/01_outline/outline.md`）：

```markdown
- **Abstract** · `sec-abstract` · abstract · p1 · 1196 字符
- **Results** · `sec-1` · results · p2 · 0 字符
  - **Apparatus and denoising workﬂow for DNM** · `sec-2` · subsection · p2-3 · 7230 字符
  - **Detecting rare EVs in serum** · `sec-5` · subsection · p6-7 · 7729 字符
- **Methods** · `sec-10` · methods · p9
  - **Measurement systems** · `sec-12` · subsection · p9 · 2166 字符
- **Discussion** · `sec-6` · discussion · p7 · 1525 字符

## 被剔除的伪标题
| `sec-7` | Background + 3×S.D. (Free antibody) | p8 | 文字形如图内标签/句子碎片 |
| `sec-9` | integrate new data modalities, such as Raman spectroscopy52 | p8 | 以小写字母开头：句子的续写 |
```

一条章节笔记（`work/02_notes/notes.jsonl`）：

```json
{"id":"n016","kind":"section","ref":"sec-4","field":"result",
 "text":"用 110 nm 微球在 PBS 中逐级稀释，检出颗粒数与稀释倍率成线性关系，据此给出的可检出浓度至少为 2.82 × 10^3 颗粒/mL。",
 "anchors":["p4b50"],"verify":"auto"}
```

论文卡片的几行（`work/03_render/card.md`）：

```markdown
| 让结论成立的前提 (`preconditions`) | 结论成立的前提是：用经 20 nm 过滤的超纯水作稀释与噪声建模、1 秒纯水时序足以代表仪器噪声、检出阈固定为 SNR=18 且排除 99.9% 的 PBS 峰、一致解取中位数。 | [p10·b136] [p10·b145] [p6·b58] [p2·b26] |
| 材料问题 (`caveats`) | 解析器报出不确定项：出现可疑字符 ['pð']，疑似 PDF 的 ToUnicode 映射把数学括号/符号替换成了拉丁字母。 | [p1·b19] [p1·b20] |
```

核验摘要（`work/04_verify/verify.json`）：

```json
{"notes_total": 62, "findings_error": 0, "findings_warn": 0,
 "section_coverage_ratio": 0.8, "number_grounding": 1.0}
```

## 4. 确认核验真的会失败

```bash
python - <<'PY'
import json, pathlib
p = pathlib.Path("work/02_notes/notes.jsonl")
rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
rows[0]["text"] = "编造一个数：检出限 7 nm。"
p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
PY
python scripts/sn.py verify --work work --notes work/02_notes/notes.jsonl; echo "exit=$?"
# [verify] ... error=1 ...      （numbers_grounded：7 不在锚点原文里）
# exit=2
```
