#!/usr/bin/env python3
"""sn.py -- 文献总结与结构化笔记流水线（构建在 pdf-paper-parser 之上）

不解析 PDF：版面、阅读顺序、章节树、图表、公式全部来自 `文献提取skill`。
本脚本只做笔记层：重建骨架、生成笔记请求、校验锚点、渲染与取证。

    python sn.py doctor
    python sn.py outline  --pdf paper.pdf --work work          # 或 --parsed x.parsed.json
    python sn.py plan     --work work
    #   按 work/02_notes/plan.jsonl 写 work/02_notes/notes.jsonl
    python sn.py verify   --work work --notes work/02_notes/notes.jsonl
    python sn.py render   --work work --notes work/02_notes/notes.jsonl
    python sn.py qc       --work work --notes work/02_notes/notes.jsonl --pdf paper.pdf
    python sn.py report   --work work --notes work/02_notes/notes.jsonl

    python sn.py case prepare  --case /input/case.json --work /app/work --out /app/output
    python sn.py case finalize --case /input/case.json --work /app/work --out /app/output
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from snlib import outline as outline_mod
from snlib import qc as qc_mod
from snlib import render as render_mod
from snlib import source as source_mod
from snlib import verify as verify_mod
from snlib.notes import Note, load_notes, load_schema, save_notes
from snlib.outline import Node

VERSION = "1.0.0"
ASSETS = HERE.parent / "assets"
SCHEMA_PATH = ASSETS / "field_schema.json"

#: which note fields each section role should produce
FIELDS_BY_ROLE = {
    "abstract": ["purpose", "method", "result", "conclusion"],
    "results": ["purpose", "method", "result", "conclusion"],
    "section": ["purpose", "method", "result", "conclusion"],
    "subsection": ["purpose", "result", "conclusion"],
    "discussion": ["result", "conclusion"],
    "methods": ["method"],
    "introduction": ["purpose"],
}


def workdir(p: str) -> Path:
    w = Path(p)
    for sub in ("00_parse", "01_outline", "02_notes", "03_render", "04_verify", "05_figures"):
        (w / sub).mkdir(parents=True, exist_ok=True)
    return w


def load_state(w: Path) -> Dict:
    p = w / "state.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_state(w: Path, state: Dict) -> None:
    (w / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2),
                                  encoding="utf-8")


def _outline(w: Path):
    data = json.loads((w / "01_outline" / "outline.json").read_text(encoding="utf-8"))
    nodes = [Node(sid=n["id"], title=n["title"], level=n["level"], page=n["page"],
                  role=n["role"], block_ids=n["block_ids"], n_chars=n["n_chars"],
                  pages=n["pages"], children=n["children"], parent=n["parent"])
             for n in data["nodes"]]
    return nodes, data["rejected"], data["debug"]


def _source(w: Path) -> source_mod.Source:
    state = load_state(w)
    return source_mod.load_source(Path(state["parsed_json"]))


# ---------------------------------------------------------------------------
def cmd_doctor(args) -> int:
    print(f"sn {VERSION} · python {sys.version.split()[0]}")
    try:
        pdir, how = source_mod.find_parser(args.parser_dir)
    except source_mod.ParserNotFound as exc:
        print(f"[x] 解析器未找到\n{exc}")
        return 3
    caps = source_mod.parser_capabilities(pdir)
    print(f"[ok] 解析器: {pdir}\n     定位: {how}")
    print(f"     版本: {json.dumps(caps.get('version'), ensure_ascii=False)}")
    print(f"     能力: --max-pages={caps['has_max_pages']} --pages={caps['has_pages']}")
    try:
        import pymupdf  # noqa
        print("[ok] PyMuPDF（页面渲染 / 版式取证）")
    except Exception:
        print("[!] PyMuPDF 缺失：版式取证图会跳过，其余不受影响")
    print(f"[{'ok' if qc_mod.find_cjk_font() else '!'}] CJK 字体: {qc_mod.find_cjk_font()}")
    print(f"[{'ok' if SCHEMA_PATH.exists() else '!'}] 字段字典: {SCHEMA_PATH}")
    return 0


def cmd_outline(args) -> int:
    t0 = time.time()
    w = workdir(args.work)
    state = load_state(w)
    pdf_hint = args.pdf or state.get("pdf") or ""
    run = source_mod.ensure_parsed(
        pdf=Path(pdf_hint) if pdf_hint else Path("."),
        pages=args.pages, work=w, parser_dir=args.parser_dir,
        parsed_path=args.parsed, extra_args=args.parser_arg)
    src = source_mod.load_source(run.parsed_json)
    nodes, rejected, debug = outline_mod.build_outline(src)

    out = w / "01_outline"
    (out / "outline.json").write_text(json.dumps({
        "nodes": [n.as_dict() for n in nodes], "rejected": rejected, "debug": debug,
        "parsed_json": str(run.parsed_json), "parse_status": src.status,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "outline.md").write_text(outline_mod.outline_markdown(nodes, rejected),
                                    encoding="utf-8")

    doc = src.document
    state.update({
        "pdf": str(args.pdf) if args.pdf else state.get("pdf"),
        "parsed_json": str(run.parsed_json), "parse_status": src.status,
        "parser_dir": str(run.parser_dir), "parser_found_by": run.parser_filter,
        "parser_name": src.parser_name, "schema_version": src.schema_version,
        "document": {"title": doc.get("title"), "doi": doc.get("doi"),
                     "n_pages": doc.get("n_pages"), "pages_parsed": doc.get("pages_parsed"),
                     "sha256": doc.get("sha256")},
        "uncertainties": src.uncertainties,
        "nodes": len(nodes), "rejected": len(rejected),
        "outline_seconds": round(time.time() - t0, 2), "version": VERSION,
    })
    save_state(w, state)
    print(f"[outline] parsed={run.parsed_json.name} status={src.status} "
          f"nodes={len(nodes)} rejected={len(rejected)} "
          f"refs={len(src.parsed.get('references') or [])} "
          f"figures={len(src.figures)} ({time.time() - t0:.1f}s)")
    return 0


def cmd_plan(args) -> int:
    w = workdir(args.work)
    nodes, rejected, _ = _outline(w)
    src = _source(w)
    schema = load_schema(SCHEMA_PATH)
    out = w / "02_notes"

    # ---- section requests: one per section, with its own anchors可见 -------------
    reqs = []
    for n in nodes:
        if n.n_chars < 80:
            continue
        blocks = [(bid, src.blocks[bid]) for bid in n.block_ids if bid in src.blocks]
        context = "\n".join(
            f"[{bid}] {(blk.get('text') or '')[:300]}" for bid, blk in blocks[:40])
        reqs.append({
            "kind": "section", "ref": n.sid, "title": n.title, "role": n.role,
            "pages": n.pages, "n_chars": n.n_chars,
            "fields": FIELDS_BY_ROLE.get(n.role, ["purpose"]),
            "context": context[:6000],
            "instructions": [
                "每个 field 一条笔记，text 写中文、一句话到三句话，不要复制原文长段",
                "anchors 只能取上面 [] 里的块号；一条笔记 1-3 个锚点",
                "text 里出现的数字必须能在所引锚点原文里找到",
                "引文用「」，且必须是锚点原文的逐字子串",
                "该章节没有对应内容时，写 not_reported 并给 candidates（最接近的块号）",
            ],
        })

    # ---- card request: one for the whole paper --------------------------------
    head = []
    for n in nodes[:14]:
        head.append(f"{n.title} ({n.role}, p{n.pages[0]}, {n.n_chars} chars) -> "
                    f"{', '.join(n.block_ids[:3])}")
    card_req = {
        "kind": "card", "ref": "paper_card",
        "fields": list(schema["fields"].keys()),
        "outline": head,
        "uncertainties": src.uncertainties,
        "instructions": [
            "按字段字典逐字段填写；每字段 1 条笔记，anchors 指向具体块号",
            "preconditions 必须写出让结论成立的前提（样品、条件、假设）",
            "caveats 必须转述 uncertainties 里的问题",
            "找不到的字段写 not_reported 并给 candidates",
        ],
    }
    (out / "plan.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in reqs + [card_req]),
        encoding="utf-8")
    (out / "notes.template.jsonl").write_text(
        "\n".join(json.dumps({"id": "", "kind": r["kind"], "ref": r["ref"],
                              "field": (r["fields"][0] if r["kind"] == "section"
                                        else r["fields"][0]),
                              "text": "", "anchors": [], "verify": "auto"},
                             ensure_ascii=False)
                  for r in reqs + [card_req]), encoding="utf-8")
    print(f"[plan] section_requests={len(reqs)} + card=1 -> {out / 'plan.jsonl'}")
    return 0


def cmd_verify(args) -> int:
    w = workdir(args.work)
    nodes, rejected, _ = _outline(w)
    src = _source(w)
    schema = load_schema(SCHEMA_PATH)
    notes = load_notes(Path(args.notes))
    findings, summary = verify_mod.check(notes, nodes, src, schema, rejected)
    findings = verify_mod.dedupe(findings)

    out = w / "04_verify"
    summary["findings_error"] = sum(1 for f in findings if f.severity == "error")
    summary["findings_warn"] = sum(1 for f in findings if f.severity == "warn")
    summary["findings_by_check"] = {}
    for f in findings:
        summary["findings_by_check"][f.check] = \
            summary["findings_by_check"].get(f.check, 0) + 1
    (out / "verify.json").write_text(json.dumps(
        {"summary": summary, "findings": [f.as_dict() for f in findings]},
        ensure_ascii=False, indent=2), encoding="utf-8")
    with open(out / "findings.csv", "w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["note", "check", "severity", "detail", "evidence"])
        for f in findings:
            wr.writerow([f.note, f.check, f.severity, f.detail, f.evidence])
    print(f"[verify] notes={summary['notes_total']} error={summary['findings_error']} "
          f"warn={summary['findings_warn']} "
          f"section_cov={summary['section_coverage_ratio']} "
          f"number_grounding={summary['number_grounding']}")
    return 0 if summary["findings_error"] == 0 else 2


def cmd_render(args) -> int:
    w = workdir(args.work)
    nodes, rejected, _ = _outline(w)
    src = _source(w)
    schema = load_schema(SCHEMA_PATH)
    notes = load_notes(Path(args.notes))
    state = load_state(w)
    meta = {"title": (state.get("document") or {}).get("title", ""),
            "doi": (state.get("document") or {}).get("doi", ""),
            "parse_status": state.get("parse_status"),
            "parser": state.get("parser_name"), "rejected": len(rejected)}
    out = w / "03_render"
    render_mod.write_notes_md(out / "notes.md", notes, nodes, meta)
    render_mod.write_card_md(out / "card.md", notes, schema, meta)
    render_mod.write_anchors_csv(out / "anchors.csv", notes, src)
    render_mod.write_notes_html(out / "notes.html", notes, nodes, meta)
    render_mod.write_notes_json(out / "notes.json", notes, nodes, meta)
    print(f"[render] -> {out} (notes.md / card.md / notes.html / anchors.csv / notes.json)")
    return 0


def cmd_qc(args) -> int:
    w = workdir(args.work)
    nodes, rejected, _ = _outline(w)
    notes = load_notes(Path(args.notes))
    src = _source(w)
    state = load_state(w)
    fig = w / "05_figures"
    made = []
    if qc_mod.section_map(fig / "fig1_section_map.png", nodes, rejected):
        made.append("fig1_section_map.png")
    if qc_mod.anchor_coverage(fig / "fig2_anchor_coverage.png", nodes, notes):
        made.append("fig2_anchor_coverage.png")
    pdf = Path(args.pdf or state.get("pdf") or "")
    if pdf.exists():
        for pno in (1, min(3, (state.get("document") or {}).get("pages_parsed") or 3)):
            raw = fig / f"page{pno}_original.png"
            if qc_mod.render_page(pdf, pno, raw):
                made.append(raw.name)
                if qc_mod.page_overlay(pdf, raw, nodes, pno,
                                       fig / f"page{pno}_sections.png",
                                       source=src):
                    made.append(f"page{pno}_sections.png")
    if qc_mod.note_mix(fig / "fig4_note_mix.png", notes):
        made.append("fig4_note_mix.png")
    print(f"[qc] figures={len(made)}: {', '.join(made)}")
    return 0


def cmd_report(args) -> int:
    w = workdir(args.work)
    nodes, rejected, debug = _outline(w)
    notes = load_notes(Path(args.notes))
    state = load_state(w)
    src = _source(w)
    schema = load_schema(SCHEMA_PATH)
    vp = w / "04_verify" / "verify.json"
    v = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {"summary": {}, "findings": []}

    required = [f for f, s in schema["fields"].items() if s.get("required")]
    have = {n.ref for n in notes if n.kind == "card"}
    missing = [f for f in required if f not in have]
    n_sections_with_notes = len({n.ref for n in notes if n.kind == "section"})
    status = "success"
    if not notes:
        status = "failed"
    elif missing or (v["summary"].get("findings_error") or 0) > 0:
        status = "partial"

    result = {
        "case_id": args.case_id or state.get("case_id") or w.name,
        "status": status,
        "skill": {"name": "paper-notes", "version": VERSION,
                  "built_on": {"skill": "pdf-paper-parser",
                               "path": state.get("parser_dir"),
                               "schema_version": state.get("schema_version"),
                               "reading_order_model": state.get("parser_name")}},
        "input": {"pdf": state.get("pdf"), "parsed_json": state.get("parsed_json"),
                  "document": state.get("document"),
                  "parse_status": state.get("parse_status")},
        "outputs": {"outline": "01_outline/outline.json",
                    "outline_md": "01_outline/outline.md",
                    "notes_md": "03_render/notes.md",
                    "card_md": "03_render/card.md",
                    "notes_html": "03_render/notes.html",
                    "notes_json": "03_render/notes.json",
                    "anchors_csv": "03_render/anchors.csv",
                    "verification": "04_verify/verify.json",
                    "findings": "04_verify/findings.csv"},
        "counts": {
            "sections_total": len(nodes),
            "sections_with_notes": n_sections_with_notes,
            "pseudo_headings_rejected": len(rejected),
            "notes_total": len(notes),
            "card_fields_required": len(required),
            "card_fields_missing": missing,
            "anchors_total": sum(len(n.anchors) for n in notes),
            "findings_error": v["summary"].get("findings_error", 0),
            "findings_warn": v["summary"].get("findings_warn", 0),
            "section_coverage_ratio": v["summary"].get("section_coverage_ratio"),
            "number_grounding": v["summary"].get("number_grounding"),
            "quote_grounding": v["summary"].get("quote_grounding"),
        },
        "evidence": {
            "anchor_format": "p<page>b<block>（页从 0 起），与 parsed.json blocks[].id 一致",
            "skeleton_source": debug.get("skeleton_source"),
            "rejected_headings": rejected,
            "figures": sorted(p.name for p in (w / "05_figures").glob("*.png")),
            "document_sha256": (state.get("document") or {}).get("sha256"),
        },
        "uncertainty": {
            "parser_uncertainties": state.get("uncertainties", []),
            "human_review_queue": [f for f in v["findings"] if f["severity"] in ("warn", "error")][:60],
            "fields_human_verify": [f for f, s in schema["fields"].items()
                                    if s.get("verify") == "human"],
            "not_reported_fields": [n.ref for n in notes
                                    if n.kind == "card" and n.text.strip() == "not_reported"],
        },
        "limits": [
            "不做版面解析：章节树、图表与页序全部来自 pdf-paper-parser",
            "笔记正文由调用方模型撰写；本 Skill 只保证每条笔记可回查、数字可对账",
            "图内文字默认不进入笔记；如需，请看 parsed.json figures[].inner_text",
            "参考文献只做编号存在性校验，不做条目解析",
        ],
    }
    (w / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
    print(f"[report] status={status} notes={len(notes)} "
          f"missing_fields={len(missing)} error={result['counts']['findings_error']} "
          f"-> {w / 'result.json'}")
    return 0


# ---------------------------------------------------------------------------
def _load_case(p: Path) -> Dict:
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        return {}


def _first(d: Dict, keys, default=None):
    for k in keys:
        if d.get(k) not in (None, "", []):
            return d[k]
    return default


def _resolve_pdf(cand, case_path: Path) -> Optional[str]:
    if not cand:
        return None
    p = Path(str(cand)).expanduser()
    for t in (p, case_path.parent / p, Path("/input") / p.name, Path("/input") / p):
        if t.exists():
            return str(t.resolve())
    found = sorted(case_path.parent.rglob("*.pdf")) if case_path.parent.exists() else []
    return str(found[0].resolve()) if found else str(p)


def cmd_case(args) -> int:
    w = workdir(args.work)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    case_path = Path(args.case)
    case = _load_case(case_path)
    case_id = _first(case, ("case_id", "id", "name", "title"), w.name)
    pdf = args.pdf or _resolve_pdf(
        _first(case, ("pdf", "pdf_path", "file", "path", "material")), case_path)
    state = load_state(w)
    state["case_id"] = case_id
    save_state(w, state)

    if args.stage == "prepare":
        rc = cmd_outline(argparse.Namespace(work=args.work, pdf=pdf, pages=None,
                                           parser_dir=args.parser_dir, parsed=None,
                                           parser_arg=None))
        if rc != 0:
            return rc
        cmd_plan(argparse.Namespace(work=args.work))
        notes = Path(args.work) / "02_notes" / "notes.jsonl"
        if not notes.exists():
            (out / "result.json").write_text(json.dumps({
                "case_id": case_id, "status": "partial",
                "reason": "骨架与笔记请求已生成，等待写入 notes.jsonl",
                "skill": {"name": "paper-notes", "version": VERSION},
                "outputs": {"outline": "01_outline/outline.json",
                            "plan": "02_notes/plan.jsonl"},
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[case:prepare] {case_id} -> 见 {args.work}/02_notes/plan.jsonl")
        return 0

    notes = Path(args.work) / "02_notes" / "notes.jsonl"
    if not notes.exists():
        (out / "result.json").write_text(json.dumps({
            "case_id": case_id, "status": "failed",
            "reason": "找不到 notes.jsonl：笔记尚未撰写",
            "skill": {"name": "paper-notes", "version": VERSION}},
            ensure_ascii=False, indent=2), encoding="utf-8")
        return 3
    cmd_verify(argparse.Namespace(work=args.work, notes=str(notes)))
    cmd_render(argparse.Namespace(work=args.work, notes=str(notes)))
    cmd_qc(argparse.Namespace(work=args.work, notes=str(notes), pdf=pdf))
    cmd_report(argparse.Namespace(work=args.work, notes=str(notes), case_id=case_id))

    import shutil
    for rel, name in [("03_render/notes.md", "notes.md"),
                      ("03_render/card.md", "card.md"),
                      ("03_render/notes.html", "notes.html"),
                      ("03_render/notes.json", "notes.json"),
                      ("03_render/anchors.csv", "anchors.csv"),
                      ("01_outline/outline.json", "outline.json"),
                      ("04_verify/verify.json", "verification.json"),
                      ("04_verify/findings.csv", "findings.csv")]:
        src = Path(args.work) / rel
        if src.exists():
            shutil.copy(src, out / name)
    figs = Path(args.work) / "05_figures"
    if figs.exists():
        (out / "figures").mkdir(exist_ok=True)
        for png in sorted(figs.glob("*.png")):
            shutil.copy(png, out / "figures" / png.name)
    payload = json.loads((Path(args.work) / "result.json").read_text(encoding="utf-8"))
    payload["artifacts"] = sorted(p.name for p in out.iterdir() if p.is_file())
    (out / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    print(f"[case:finalize] {payload['status']} -> {out / 'result.json'}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="sn", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"sn {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("doctor", help="自检")
    p.add_argument("--parser-dir", default=None)
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("outline", help="解析（或读 parsed.json）并重建章节骨架")
    p.add_argument("--pdf", default=None)
    p.add_argument("--pages", default=None)
    p.add_argument("--work", default="work")
    p.add_argument("--parsed", default=None)
    p.add_argument("--parser-dir", default=None)
    p.add_argument("--parser-arg", action="append", default=None)
    p.set_defaults(func=cmd_outline)

    p = sub.add_parser("plan", help="生成逐章节 + 卡片的笔记请求")
    p.add_argument("--work", default="work")
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("verify", help="锚点/数字/覆盖/字段校验（error 退出码 2）")
    p.add_argument("--work", default="work")
    p.add_argument("--notes", default="work/02_notes/notes.jsonl")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("render", help="notes.md / card.md / notes.html / anchors.csv")
    p.add_argument("--work", default="work")
    p.add_argument("--notes", default="work/02_notes/notes.jsonl")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("qc", help="骨架图 / 覆盖图 / 版面取证图")
    p.add_argument("--work", default="work")
    p.add_argument("--notes", default="work/02_notes/notes.jsonl")
    p.add_argument("--pdf", default=None)
    p.set_defaults(func=cmd_qc)

    p = sub.add_parser("report", help="汇总 result.json")
    p.add_argument("--work", default="work")
    p.add_argument("--notes", default="work/02_notes/notes.jsonl")
    p.add_argument("--case-id", default=None)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("case", help="平台适配：/input/case.json -> /app/output")
    p.add_argument("stage", choices=("prepare", "finalize"))
    p.add_argument("--case", default="/input/case.json")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--out", default="/app/output")
    p.add_argument("--pdf", default=None)
    p.add_argument("--parser-dir", default=None)
    p.set_defaults(func=cmd_case)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
