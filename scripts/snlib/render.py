"""render.py -- turn note rows into something a human reads and a tool searches.

Four artefacts, one model:
  notes.md     section-ordered notes with anchors, for reading
  card.md      the paper card: fixed fields, one screen, comparable across papers
  anchors.csv  every note ↔ every anchor ↔ page, for spot checks
  notes.html   searchable: filter by section / kind / field / anchor (no build step)

The HTML is deliberately a single self-contained file with the notes embedded as
JSON: a reviewer can search it offline, and it needs no server to be useful.
"""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Dict, List, Sequence

from .notes import Note
from .outline import Node

KIND_LABEL = {"section": "章节笔记", "card": "论文卡片", "knowledge": "知识点"}
FIELD_LABEL = {
    "purpose": "目的", "method": "方法", "result": "结果", "conclusion": "结论",
    "research_question": "研究问题", "data": "数据", "methods": "方法", "conditions": "实验条件",
    "key_findings": "主要发现", "limitations": "局限", "preconditions": "让结论成立的前提",
    "novelty": "新颖性", "metrics": "评价指标", "baselines": "对比基线",
    "task_setting": "任务设定", "open_questions": "未解问题", "caveats": "材料问题",
    "term": "术语", "definition": "定义",
}


def anchor_ref(a: str) -> str:
    """`p2b14` -> `[p2·b14]`, the same shape the parser's evidence.md uses."""
    if a.startswith("p") and "b" in a:
        page, _, blk = a.partition("b")
        return f"[{page}·b{blk}]"
    return f"[{a}]"


def anchors_cell(anchors: Sequence[str]) -> str:
    return " ".join(anchor_ref(a) for a in anchors) if anchors else "—"


def write_notes_md(path: Path, notes: Sequence[Note], nodes: Sequence[Node],
                   meta: Dict) -> None:
    by_ref: Dict[str, List[Note]] = {}
    for n in notes:
        if n.kind == "section":
            by_ref.setdefault(n.ref, []).append(n)
    out = [f"# 结构化笔记 · {meta.get('title', 'paper')}", ""]
    if meta.get("doi"):
        out += [f"> DOI: {meta['doi']} · 解析状态: {meta.get('parse_status')} · "
                f"章节骨架来自解析器 `{meta.get('parser')}`（已剔除 "
                f"{meta.get('rejected')} 个伪标题）", ""]
    order = ["purpose", "method", "result", "conclusion"]
    for node in nodes:
        rows = by_ref.get(node.sid)
        if not rows:
            continue
        depth = max(2, min(6, node.level + 1))
        out += [f"{'#' * depth} {node.title}", ""]
        out += [f"*{node.role} · p{node.pages[0]}"
                + (f"-{node.pages[-1]}" if len(node.pages) > 1 else "")
                + f" · {node.n_chars} 字符*", ""]
        rows.sort(key=lambda n: order.index(n.field_name)
                  if n.field_name in order else 99)
        for n in rows:
            label = FIELD_LABEL.get(n.field_name, n.field_name)
            out.append(f"- **{label}**：{n.text} {anchors_cell(n.anchors)}")
        out.append("")
    Path(path).write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


def write_card_md(path: Path, notes: Sequence[Note], schema: Dict, meta: Dict) -> None:
    fields = {n.ref: n for n in notes if n.kind == "card"}
    out = [f"# 论文卡片 · {meta.get('title', 'paper')}", ""]
    out += [f"| 字段 | 内容 | 锚点 |", "|-|-|-|"]
    for fname, spec in (schema.get("fields") or {}).items():
        n = fields.get(fname)
        label = FIELD_LABEL.get(fname, fname)
        if n is None:
            out.append(f"| {label} (`{fname}`) | — | — |")
            continue
        text = n.text.replace("|", "\\|")
        out.append(f"| {label} (`{fname}`) | {text} | {anchors_cell(n.anchors)} |")
    know = [n for n in notes if n.kind == "knowledge"]
    if know:
        out += ["", "## 知识点", "", "| 术语 | 类型 | 说明 | 锚点 |", "|-|-|-|-|"]
        for n in know:
            out.append(f"| {n.term or n.ref} | {n.ntype or '—'} | "
                       f"{n.text.replace('|', chr(92) + '|')} | {anchors_cell(n.anchors)} |")
    Path(path).write_text("\n".join(out) + "\n", encoding="utf-8")


def write_anchors_csv(path: Path, notes: Sequence[Note], source) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["note_id", "kind", "ref", "field", "verify", "anchor",
                    "page_1based", "anchor_chars", "note_text"])
        for n in notes:
            if not n.anchors:
                w.writerow([n.id, n.kind, n.ref, n.field_name, n.verify, "", "", 0, n.text])
                continue
            for a in n.anchors:
                b = source.blocks.get(a) or {}
                w.writerow([n.id, n.kind, n.ref, n.field_name, n.verify, a,
                            int(b.get("page", 0)) + 1, len(b.get("text") or ""), n.text])


CSS = """
:root{--ink:#111827;--muted:#6b7280;--line:#e5e7eb;--accent:#0f766e;--warn:#b45309}
*{box-sizing:border-box}
body{font-family:"Microsoft YaHei","Noto Sans CJK SC",-apple-system,Segoe UI,sans-serif;
     margin:0;padding:20px 28px 60px;color:var(--ink);line-height:1.65;background:#fff}
h1{font-size:20px;margin:0 0 2px}
.meta{color:var(--muted);font-size:12px;margin-bottom:14px}
.bar{position:sticky;top:0;background:#fff;padding:8px 0 12px;border-bottom:1px solid var(--line);
     display:flex;gap:10px;flex-wrap:wrap;align-items:center;z-index:5}
input,select{font:inherit;font-size:13px;padding:5px 8px;border:1px solid var(--line);border-radius:6px}
input[type=search]{min-width:320px}
.count{color:var(--muted);font-size:12px;margin-left:auto}
.sec{margin:18px 0 6px;font-weight:700;font-size:15px}
.sec small{font-weight:400;color:var(--muted);margin-left:6px;font-size:12px}
.note{display:grid;grid-template-columns:96px 1fr;gap:10px;padding:7px 0;border-bottom:1px dotted var(--line)}
.note .k{font-family:ui-monospace,Consolas,monospace;font-size:11px;color:var(--accent)}
.note .k b{display:block;color:var(--ink);font-family:inherit;font-size:12px;margin-bottom:2px}
.a{font-family:ui-monospace,Consolas,monospace;font-size:11px;color:#7c3aed;white-space:nowrap}
.hidden{display:none}
"""


def write_notes_html(path: Path, notes: Sequence[Note], nodes: Sequence[Node],
                     meta: Dict) -> None:
    tree = [{"id": n.sid, "title": n.title, "level": n.level, "role": n.role,
             "page": n.pages[0]} for n in nodes]
    rows = [{"id": n.id, "kind": n.kind, "ref": n.ref, "field": n.field_name,
             "text": n.text, "anchors": n.anchors, "verify": n.verify,
             "term": n.term} for n in notes]
    doc = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>结构化笔记 · {html.escape(meta.get('title', ''))}</title><style>{CSS}</style></head><body>
<h1>结构化笔记 · {html.escape(meta.get('title', ''))}</h1>
<div class="meta">{html.escape(meta.get('doi', ''))} · 解析 {html.escape(str(meta.get('parse_status')))}
 · {len(notes)} 条笔记 · {len(nodes)} 个章节节点 · 伪标题剔除 {meta.get('rejected', 0)} 个</div>
<div class="bar">
  <input type="search" id="q" placeholder="搜索笔记内容 / 术语 / 锚点（如 p2b14）">
  <select id="kind"><option value="">全部类型</option><option>section</option>
    <option>card</option><option>knowledge</option></select>
  <select id="sec"><option value="">全部章节</option></select>
  <span class="count" id="cnt"></span>
</div>
<div id="list"></div>
<script>
const TREE = {json.dumps(tree, ensure_ascii=False)};
const NOTES = {json.dumps(rows, ensure_ascii=False)};
const LABEL = {json.dumps(FIELD_LABEL, ensure_ascii=False)};
const secsel = document.getElementById('sec');
TREE.filter(s => s.level >= 1).forEach(s => {{
  const o = document.createElement('option');
  o.value = s.id; o.textContent = '#' + s.id + ' ' + s.title.slice(0, 40);
  secsel.appendChild(o);
}});
const byId = Object.fromEntries(TREE.map(s => [s.id, s]));
function render() {{
  const q = document.getElementById('q').value.trim().toLowerCase();
  const k = document.getElementById('kind').value;
  const s = secsel.value;
  const list = document.getElementById('list');
  list.innerHTML = '';
  let shown = 0, curSec = null;
  const notes = NOTES.filter(n => (!k || n.kind === k) && (!s || n.ref === s) &&
      (!q || (n.text + ' ' + (n.term||'') + ' ' + n.anchors.join(' ') + ' ' + n.ref).toLowerCase().includes(q)));
  notes.forEach(n => {{
    if (n.kind === 'section' && n.ref !== curSec) {{
      curSec = n.ref;
      const t = byId[n.ref] || {{title: n.ref, page: '', role: ''}};
      const h = document.createElement('div');
      h.className = 'sec';
      h.innerHTML = (t.title || n.ref) + ' <small>p' + (t.page || '') + ' · ' + n.ref + '</small>';
      list.appendChild(h);
    }}
    const d = document.createElement('div');
    d.className = 'note';
    d.innerHTML = '<div class="k"><b>' + (LABEL[n.field] || n.field || n.ref) + '</b>' + n.id + '</div>' +
      '<div>' + n.text.replace(/</g,'&lt;') + ' <span class="a">' +
      n.anchors.map(a => '[' + a.replace('b','·b') + ']').join(' ') + '</span></div>';
    list.appendChild(d);
    shown++;
  }});
  document.getElementById('cnt').textContent = shown + ' / ' + NOTES.length + ' 条';
}}
['q','kind','sec'].forEach(id => document.getElementById(id).addEventListener('input', render));
render();
</script></body></html>"""
    Path(path).write_text(doc, encoding="utf-8")


def write_notes_json(path: Path, notes: Sequence[Note], nodes: Sequence[Node],
                     meta: Dict) -> None:
    payload = {"meta": meta,
               "outline": [n.as_dict() for n in nodes],
               "notes": [n.as_dict() for n in notes]}
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                          encoding="utf-8")
