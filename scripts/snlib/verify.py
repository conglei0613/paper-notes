"""verify.py -- the checks that make a note reviewable rather than plausible.

A summary is easy to write and hard to check. These rules turn "trust me" into
"look here":

    anchors_exist       every anchor is a real parser block id
    anchor_page         a claimed page matches the anchored block's page
    numbers_grounded    every number in a note appears in its anchored blocks
    quotes_verbatim     「…」 quotes are substrings of the anchored text
    section_coverage    no substantial section is left without a note
    card_completeness   required card fields exist; not_reported carries candidates
    knowledge_dedupe    one entry per term; no two entries say the same thing
    reference_integrity citation markers point at real reference entries
    uncertainty_echo    the parser's uncertainties survive into the caveats
    no_template_leak    every section ref exists in the paper's own outline
    preconditions_hedged the "conditions" note points at hedged原文, not a platitude

Severities: error = demonstrably unsupported claim; warn = needs a human;
info = audit trail.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set

from .notes import Note, numbers_in, quotes_in
from .outline import Node
from .source import Source

HEDGE = ["only", "when", "if", "assuming", "assume", "require", "depends", "depend",
         "within", "under", "provided", "unless", "except", "limited", "limit",
         "may", "might", "could", "cannot", "not", "fail", "prone", "sensitive to"]

#: sections whose absence of notes is an error (the paper's argument depends on them)
MUST_NOTE_ROLES = {"results", "discussion", "methods", "abstract"}
MUST_NOTE_CHARS = 300
SHOULD_NOTE_CHARS = 800
#: back matter is not a reading unit: no note is expected there
SKIP_COVERAGE_ROLES = {"title", "references", "acknowledgements", "author_information",
                       "associated_content", "competing_interests",
                       "data_availability", "code_availability"}


@dataclass
class Finding:
    note: str
    check: str
    severity: str
    detail: str
    evidence: str = ""

    def as_dict(self) -> Dict:
        return {"note": self.note, "check": self.check, "severity": self.severity,
                "detail": self.detail, "evidence": self.evidence}


def _anchor_text(source: Source, anchors: Sequence[str]) -> str:
    parts = []
    for a in anchors:
        b = source.blocks.get(a)
        if b:
            parts.append(b.get("text") or "")
    return " ".join(parts)


def check(notes: Sequence[Note], nodes: Sequence[Node], source: Source,
          schema: Dict, rejected: Sequence[Dict]) -> tuple[List[Finding], Dict]:
    findings: List[Finding] = []
    by_sid = {n.sid: n for n in nodes}
    stats = {
        "notes_total": len(notes),
        "section_notes": sum(1 for n in notes if n.kind == "section"),
        "card_notes": sum(1 for n in notes if n.kind == "card"),
        "knowledge_notes": sum(1 for n in notes if n.kind == "knowledge"),
        "anchors_total": sum(len(n.anchors) for n in notes),
        "numbers_checked": 0, "numbers_grounded": 0,
        "quotes_checked": 0, "quotes_grounded": 0,
        "sections_total": len(nodes), "sections_covered": 0,
        "uncertainties_in_parser": len(source.uncertainties),
        "uncertainties_echoed": 0,
    }

    # 1) anchor existence + page ------------------------------------------------
    for n in notes:
        if not n.anchors:
            findings.append(Finding(n.id, "anchors_exist", "error",
                                    "这条笔记没有任何锚点：无法回查原文", n.text[:80]))
        for a in n.anchors:
            if a not in source.blocks:
                findings.append(Finding(n.id, "anchors_exist", "error",
                                        f"锚点 {a!r} 在 parsed.json 里不存在", n.text[:80]))
                continue
            if n.page is not None:
                actual = int(source.blocks[a].get("page", 0)) + 1
                if actual != n.page:
                    findings.append(Finding(n.id, "anchor_page", "error",
                                            f"声称第 {n.page} 页，锚点 {a} 实际在第 {actual} 页",
                                            n.text[:80]))
                    stats["numbers_checked"] = stats["numbers_checked"]

        # 2) numbers grounded in the anchors
        text_nums = numbers_in(n.text)
        if text_nums:
            pool = numbers_in(_anchor_text(source, n.anchors))
            stats["numbers_checked"] += len(text_nums)
            for num in text_nums:
                if num in pool:
                    stats["numbers_grounded"] += 1
                else:
                    findings.append(Finding(
                        n.id, "numbers_grounded", "error",
                        f"笔记里的数字 {num} 在所引锚点原文中找不到（疑为记忆或推断）",
                        _anchor_text(source, n.anchors)[:120]))

        # 3) quotes must be verbatim
        for q in quotes_in(n.text):
            stats["quotes_checked"] += 1
            pool = _anchor_text(source, n.anchors)
            if q in pool:
                stats["quotes_grounded"] += 1
            else:
                findings.append(Finding(
                    n.id, "quotes_verbatim", "error",
                    f"引文「{q[:40]}…」不是所引锚点的逐字原文", pool[:120]))

    # 4) section coverage ------------------------------------------------------
    covered: Set[str] = {n.ref for n in notes if n.kind == "section"}
    stats["sections_covered"] = len(covered & set(by_sid))
    for node in nodes:
        if node.sid in covered or node.role in SKIP_COVERAGE_ROLES:
            continue
        if node.role in MUST_NOTE_ROLES and node.n_chars >= MUST_NOTE_CHARS:
            findings.append(Finding(node.sid, "section_coverage", "error",
                                    f"章节《{node.title}》有 {node.n_chars} 字符正文却没有笔记"))
        elif node.n_chars >= SHOULD_NOTE_CHARS:
            findings.append(Finding(node.sid, "section_coverage", "warn",
                                    f"章节《{node.title}》有 {node.n_chars} 字符，建议补一条笔记"))

    # 5) card completeness -----------------------------------------------------
    fields = {n.ref: n for n in notes if n.kind == "card"}
    for fname, spec in (schema.get("fields") or {}).items():
        note = fields.get(fname)
        if spec.get("required"):
            if note is None:
                findings.append(Finding(fname, "card_completeness", "error",
                                        f"论文卡片缺必需字段 {fname}（{spec.get('hint', '')}）"))
            elif note.text.strip() in ("", "not_reported"):
                cands = note.raw.get("candidates") or []
                if note.text.strip() == "not_reported" and not cands:
                    findings.append(Finding(fname, "card_completeness", "warn",
                                            f"字段 {fname} 标为 not_reported，但没给候选锚点"))
        if note is not None and note.verify not in ("auto", "human"):
            findings.append(Finding(fname, "card_completeness", "warn",
                                    f"字段 {fname} 的 verify={note.verify!r} 非法"))

    # 6) knowledge dedupe ------------------------------------------------------
    terms: Dict[str, str] = {}
    texts: Dict[str, str] = {}
    for n in notes:
        if n.kind != "knowledge":
            continue
        key = (n.term or n.ref).strip().lower()
        if key in terms:
            findings.append(Finding(n.id, "knowledge_dedupe", "error",
                                    f"术语 {key!r} 出现两条笔记（{terms[key]} 与 {n.id}）"))
        terms[key] = n.id
        norm = re.sub(r"\s+", "", n.text)[:60]
        if norm and norm in texts:
            findings.append(Finding(n.id, "knowledge_dedupe", "warn",
                                    f"与 {texts[norm]} 内容几乎重复"))
        texts[norm] = n.id

    # 7) reference integrity ---------------------------------------------------
    n_refs = len(source.parsed.get("references", []) or [])
    if n_refs:
        for n in notes:
            for m in re.finditer(r"\^?\[(\d{1,3})(?:[,\-–]\s*\d{1,3})*\]", n.text):
                idx = int(m.group(1))
                if idx > n_refs:
                    findings.append(Finding(n.id, "reference_integrity", "warn",
                                            f"引用编号 [{idx}] 超出参考文献条目数 {n_refs}"))

    # 8) uncertainty echo ------------------------------------------------------
    all_text = " ".join(n.text for n in notes)
    for u in source.uncertainties:
        stats["uncertainties_in_parser"] += 0
        issue_key = (u.get("issue") or "")[:12]
        bid = u.get("block_id") or ""
        if (issue_key and issue_key in all_text) or (bid and bid in all_text):
            stats["uncertainties_echoed"] += 1
    if source.uncertainties and stats["uncertainties_echoed"] == 0:
        findings.append(Finding("card", "uncertainty_echo", "warn",
                                f"解析器给出 {len(source.uncertainties)} 条不确定项，"
                                "但笔记里没有转述（读者会以为材料完全干净）"))

    # 9) template leak ---------------------------------------------------------
    valid_refs = set(by_sid) | set((schema.get("fields") or {}).keys())
    for n in notes:
        if n.kind not in ("section", "card"):
            continue
        if n.ref not in valid_refs:
            findings.append(Finding(n.id, "no_template_leak", "error",
                                    f"ref={n.ref!r} 既不是本文章节也不是卡片字段："
                                    "疑似套用了通用模板"))

    # 10) preconditions must point at hedged原文 -------------------------------
    pre = fields.get("preconditions")
    if pre is not None and pre.anchors:
        pool = _anchor_text(source, pre.anchors).lower()
        if not any(h in pool for h in HEDGE):
            findings.append(Finding(pre.id, "preconditions_hedged", "warn",
                                    "preconditions 的锚点里没有条件性措辞（only/when/if/…）："
                                    "可能写成了泛指，而不是让结论成立的前提"))

    summary = _summarise(findings, stats)
    return findings, summary


def dedupe(findings: List[Finding]) -> List[Finding]:
    seen, out = set(), []
    for f in findings:
        key = (f.note, f.check, f.severity, f.detail)
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return out


def _summarise(findings: List[Finding], stats: Dict) -> Dict:
    by_sev = {"error": 0, "warn": 0, "info": 0}
    by_check: Dict[str, int] = {}
    for f in findings:
        by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
        by_check[f.check] = by_check.get(f.check, 0) + 1
    out = dict(stats)
    out.update({
        "findings_error": by_sev["error"],
        "findings_warn": by_sev["warn"],
        "findings_info": by_sev["info"],
        "findings_by_check": by_check,
        "number_grounding": (round(stats["numbers_grounded"] / stats["numbers_checked"], 4)
                             if stats["numbers_checked"] else None),
        "quote_grounding": (round(stats["quotes_grounded"] / stats["quotes_checked"], 4)
                            if stats["quotes_checked"] else None),
        "section_coverage_ratio": (round(stats["sections_covered"] / stats["sections_total"], 4)
                                   if stats["sections_total"] else None),
    })
    return out
