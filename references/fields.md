# 字段字典与核验口径（fields.md）

## 1. 论文卡片字段

`assets/field_schema.json` 是唯一来源；下表是它的可读版。

| 字段 | 必填 | 判定 | 写什么 | 常见错法 |
|-|-|-|-|-|
| `research_question` | 是 | auto | 作者要回答的具体问题 | 写成领域背景（"纳米颗粒很重要"） |
| `data` | 是 | auto | 材料/样本/数据集与规模 | 只写"实验数据"，不给规模与来源 |
| `methods` | 是 | auto | 核心方法与关键参数 | 罗列步骤，不给关键参数 |
| `conditions` | 否 | auto | 样品、环境、阈值、稀释倍数 | 与 methods 重复 |
| `key_findings` | 是 | auto | 带数字与判据的发现 | 只写"效果很好" |
| `limitations` | 是 | auto | 作者承认或材料暴露的局限 | 写通用套话（"样本量或可扩大"） |
| `preconditions` | 是 | auto | 让结论成立的前提 | 重复一遍结论；锚点无 only/when/if 等措辞 |
| `novelty` | 否 | auto | 相对已有工作的新增点 | 原文没有对比时硬编 |
| `metrics` | 否 | auto | 指标与报告值 | 只列指标名不列值 |
| `baselines` | 否 | auto | 对照/基线 | 漏掉空白对照 |
| `caveats` | 否 | human | 材料本身的问题（符号丢失、缺页） | 转述自己的推测而不是解析器的不确定项 |

`preconditions` 是本题"留得住"的核心：**结论依赖什么条件才成立**。写它的时候去原文找
条件性措辞（only / when / if / require / assuming / within / excluding），
锚点里没有这类词就会被 `preconditions_hedged` 记一条 warn。

## 2. 章节字段

| 字段 | 何时写 |
|-|-|
| `purpose` | 这一节要解决什么；摘要/结果/讨论首节几乎都需要 |
| `method` | 这一节用的手段（装置、模型、统计口径） |
| `result` | 这一节给出了什么数字/现象 |
| `conclusion` | 这一节据此主张什么 |

一条笔记只回答一个字段。把四件事写进一句话，核验时数字会全堆在同一条上，出错就定位不到。

## 3. 核验口径

| 检查 | 级别 | 判据 | 为什么重要 |
|-|-|-|-|
| `anchors_exist` | error | 锚点是真实块号 | 假锚点等于假出处 |
| `anchor_page` | error | 声明页码 = 锚点页码 | 防止"页码±1"这类常见错位 |
| `numbers_grounded` | error | 笔记数字 ⊆ 锚点原文数字 | 记忆型数字是结构化笔记最大的失真源 |
| `quotes_verbatim` | error | 「」引文是锚点原文子串 | 改写过的"引文"会误导读者 |
| `section_coverage` | error / warn | 有实质正文的章节必须有笔记 | "通读式摘要"就栽在这里 |
| `card_completeness` | error / warn | 必填字段齐全；`not_reported` 需候选 | 缺字段的卡片无法跨论文比较 |
| `knowledge_dedupe` | error / warn | 一术语一条；内容不重复 | 知识点膨胀会让笔记不可检索 |
| `reference_integrity` | warn | `[n]` 不超参考文献条数 | 引用编号是最常见的幻觉 |
| `uncertainty_echo` | warn | 解析器不确定项写进 `caveats` | 否则读者以为材料完全干净 |
| `no_template_leak` | error | 章节 ref 属于本文 | 防"套模板"：论文没有 Methods 却写 Methods |
| `preconditions_hedged` | warn | 前提锚点含条件性措辞 | 防止把结论换个说法当前提 |

## 4. 机器判定 vs 人工确认

- `verify: auto`：脚本可判定（锚点、数字、引文、覆盖、字段齐全）
- `verify: human`：需要人看语义（本字典里只有 `caveats` 默认 human，因为"材料问题是否
  影响结论"要人判断）

`result.json.uncertainty.human_review_queue` 列出全部 warn/error，评审按此复核。

## 5. 自测（确认核验真的在跑）

```bash
python - <<'PY'
import json, pathlib
p = pathlib.Path("work/02_notes/notes.jsonl")
rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
rows[0]["text"] = "编造一个数：检出限 7 nm。"
p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
PY
python scripts/sn.py verify --work work --notes work/02_notes/notes.jsonl
echo "exit=$?"     # 应为 2，并报 numbers_grounded
```

改回原文后退出码应恢复 0。
