"""outline.py -- rebuild the paper's OWN skeleton, then sanitize the parser's noise.

"对得上"(alignment) means the note's backbone must be the paper's sections in the
paper's order -- not a generic Introduction/Methods/Results template, and not
whatever the section detector happened to emit.

The parser gives us `sections[]` plus `flow` headings. In real PDFs that skeleton
is mostly right but not clean: figure axis labels and mid-sentence fragments also
look like headings (this paper has three such cases, e.g. "Background + 3×S.D.
(PBS)" is an axis label). So this module does two things:

1. build the structural tree from the parser (levels, block ranges, pages);
2. *reject* heading candidates that are provably not sections, recording why.

Rejections are part of the deliverable: a reviewer can see what was dropped and
disagree.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .source import Source

# ---------------------------------------------------------------------------
# role vocabulary
# ---------------------------------------------------------------------------
ROLE_PATTERNS: List[Tuple[str, str]] = [
    ("abstract", r"abstract"),
    ("introduction", r"(introduction|background)"),
    ("results", r"(results( and discussion)?|findings)"),
    ("discussion", r"(discussion|conclusions?)"),
    ("methods", r"(methods?|materials and methods|online methods|experimental( section)?|"
                r"experimental procedures?|star methods)"),
    ("data_availability", r"data availability"),
    ("code_availability", r"code availability"),
    ("references", r"(references|bibliography|literature cited)"),
    ("acknowledgements", r"(acknowledg\w*|funding)"),
    ("associated_content", r"(associated content|supporting information|supplementary)"),
    ("author_information", r"(author information|notes|conflicts? of interest|"
                           r"competing interests?|author contributions)"),
    ("competing_interests", r"(competing interests?|conflicts? of interest)"),
    ("author_contributions", r"author contributions"),
    ("additional_info", r"(additional information|supplementary)"),
]

#: sentences / axis labels that the section detector mislabels as headings
FALSE_HEADING_PATTERNS = [
    r"^\d*\.?\d*\s*[×x]\s*S\.?D\.?",       # "3×S.D." axis labels
    r"^(background|noise|signal|count|time)\b.*[()×]",  # axis tick text
    r"^(and|but|or|which|that|where|with|from|for|to|in|of)\b",  # sentence fragment
    r"[a-z],\s*such as",                   # "integrate new data modalities, such as..."
    r"^\W+$",
]


@dataclass
class Node:
    sid: str
    title: str
    level: int
    page: int                      # 0-based, like parsed.json; as_dict() reports 1-based
    role: str = ""
    block_ids: List[str] = field(default_factory=list)
    n_chars: int = 0
    pages: List[int] = field(default_factory=list)   # 1-based
    children: List[str] = field(default_factory=list)   # child sids
    parent: Optional[str] = None

    def as_dict(self) -> Dict:
        return {"id": self.sid, "title": self.title, "level": self.level,
                "page": self.page + 1, "pages": self.pages, "role": self.role,
                "block_ids": self.block_ids, "n_chars": self.n_chars,
                "children": self.children, "parent": self.parent}


def role_of(title: str, level: int, is_title: bool = False) -> str:
    if is_title:
        return "title"
    low = title.strip().lower()
    # ACS/Wiley decorate headings ("■ RESULTS AND DISCUSSION", "● Methods").
    # Strip the leading symbols before matching, otherwise every role lookup
    # misses and the note planner falls back to the generic field set.
    low = re.sub(r"^[^a-z0-9]+", "", low)
    low = re.sub(r"^\d+(\.\d+)*\.?\s+", "", low)      # "2.1 Methods" -> "methods"
    for role, pat in ROLE_PATTERNS:
        # full match: "Experimental procedure for denoising" is a subsection,
        # not the Methods section itself
        if re.fullmatch(pat, low):
            return role
    return "section" if level <= 1 else "subsection"


def why_false_heading(title: str, source: Source, blocks: Sequence[Dict]) -> Optional[str]:
    """Return a reason when a 'heading' is provably not a section."""
    t = title.strip()
    low = t.lower()
    for pat in FALSE_HEADING_PATTERNS:
        if re.match(pat, low):
            return f"文字形如图内标签/句子碎片（pattern {pat}）"
    if t[:1].islower():
        return "以小写字母开头：是句子的续写，不是标题"
    if re.search(r"\d{1,3}\s*$", t) and len(t.split()) > 6:
        return "长句以文献编号结尾：是正文句子，不是标题"
    if len(t.split()) > 14:
        return "超过 14 个词：不像标题"
    # Only *tiny* text inside a graphic is a label. A real section can also sit
    # inside a page-wide figure bbox (this paper's "Discussion" does), so the
    # bbox test alone would delete whole sections.
    total = sum(len(b.get("text") or "") for b in blocks)
    if total < 120:
        for f in source.figures.values():
            bx = f.get("bbox")
            if not bx:
                continue
            if any((b.get("bbox") or [0, 0, 0, 0])[0] >= bx[0] - 2 and
                   (b.get("bbox") or [0, 0, 0, 0])[1] >= bx[1] - 2 and
                   (b.get("bbox") or [0, 0, 0, 0])[2] <= bx[2] + 2 and
                   (b.get("bbox") or [0, 0, 0, 0])[3] <= bx[3] + 2 for b in blocks):
                return f"极短文本且落图区 bbox 内（figure {f.get('id')}）：图内标签"
    return None


def build_outline(source: Source) -> Tuple[List[Node], List[Dict], Dict]:
    """Return (nodes in document order, rejected candidates, debug)."""
    nodes: Dict[str, Node] = {}
    rejected: List[Dict] = []
    title_block = None

    for s in source.parsed.get("sections", []) or []:
        sid = s.get("id") or ""
        title = (s.get("title") or "").strip()
        if not sid or not title:
            continue
        block_ids = [b for b in (s.get("blocks") or []) if b in source.blocks]
        blocks = [source.blocks[b] for b in block_ids]
        is_title = s.get("level") == 0
        reason = None if is_title else why_false_heading(title, source, blocks)
        if reason:
            rejected.append({"id": sid, "title": title[:120], "level": s.get("level"),
                             "page": (s.get("page") or 0) + 1, "reason": reason})
            continue
        pages = sorted({int(source.blocks[b].get("page", 0)) + 1 for b in block_ids}) or \
            [(s.get("page") or 0) + 1]
        raw_level = s.get("level")
        level = 1 if raw_level is None else int(raw_level)   # level 0 = document title
        node = Node(sid=sid, title=title, level=level,
                    page=(s.get("page") or 0),
                    role=role_of(title, level, is_title),
                    block_ids=block_ids,
                    n_chars=sum(len(source.blocks[b].get("text") or "") for b in block_ids),
                    pages=pages)
        nodes[sid] = node
        if is_title:
            title_block = sid

    # parent/children from level nesting, in document order
    order = [s.get("id") for s in source.parsed.get("sections", []) or []
             if s.get("id") in nodes]
    stack: List[Node] = []
    for sid in order:
        node = nodes[sid]
        while stack and stack[-1].level >= node.level:
            stack.pop()
        if stack:
            node.parent = stack[-1].sid
            stack[-1].children.append(sid)
        stack.append(node)

    # the abstract has no heading of its own: attach the first long para after
    # the title to a synthetic node so section notes can address it
    if title_block:
        t = nodes[title_block]
        for f in source.parsed["flow"]:
            if f.get("kind") == "para" and f.get("page") == 0 and \
                    len(f.get("text") or "") > 400:
                nodes["sec-abstract"] = Node(
                    sid="sec-abstract", title="Abstract", level=t.level + 1, page=0,
                    role="abstract", block_ids=list(f.get("block_ids") or []),
                    n_chars=len(f.get("text") or ""), pages=[1], parent=title_block)
                t.children.insert(0, "sec-abstract")
                break

    ordered = [nodes[s] for s in (["sec-abstract"] if "sec-abstract" in nodes else [])]
    ordered += [nodes[sid] for sid in order]
    promoted: List[Dict] = []
    ordered = promote_runin_headings(ordered, source, promoted)
    debug = {
        "sections_in_parser": len(source.parsed.get("sections", []) or []),
        "nodes": len(ordered), "rejected": len(rejected),
        "promoted_runin": promoted,
        "skeleton_source": "parsed.json sections[] + flow headings（位置与层级来自解析器）；"
                           "无小节的长章节再用粗体行内标题细分",
        "roles": {n.sid: n.role for n in ordered},
    }
    return ordered, rejected, debug


# ---------------------------------------------------------------------------
# run-in headings: bold, short, unpunctuated blocks that the section detector
# dropped because ACS/Wiley sets them as bold paragraphs, not as headings
# ---------------------------------------------------------------------------
RUNIN_MAX_CHARS = 120
RUNIN_MAX_WORDS = 16


def _is_runin_heading(b: Dict, nxt: Optional[Dict]) -> bool:
    t = (b.get("text") or "").strip()
    if not t or not b.get("bold"):
        return False
    # figure panel labels ("a", "c", "e") are bold and standalone: a title has
    # to be more than a couple of characters and more than one word
    if len(t) < 8 or len(t.split()) < 2:
        return False
    if not re.match(r"^[A-Z0-9\u4e00-\u9fff]", t):
        return False
    if len(t) > RUNIN_MAX_CHARS or len(t.split()) > RUNIN_MAX_WORDS:
        return False
    if t.endswith((".", "。", ",")):
        return False
    if (b.get("type") or "") not in ("paragraph", "footnote"):
        return False
    # two bold blocks in a row is an emphasised paragraph or a name list,
    # not a run-in head
    if nxt is not None and nxt.get("bold") and \
            (nxt.get("size") or 0) >= (b.get("size") or 0) - 0.5:
        return False
    return True


def promote_runin_headings(nodes: List[Node], source: Source,
                           promoted: List[Dict]) -> List[Node]:
    """Split a long leaf section at its internal bold run-in headings.

    Only applied to leaves with no detected sub-sections and >1200 characters,
    so a paper whose section tree is already complete is untouched. Back matter
    is exempt: "Corresponding Authors" / "Authors" are bold and short, but they
    are not reading units.
    """
    BACK_MATTER = {"author_information", "references", "acknowledgements",
                   "associated_content", "competing_interests", "data_availability",
                   "code_availability"}
    out: List[Node] = []
    for node in nodes:
        if node.children or node.n_chars < 1200 or node.role in BACK_MATTER:
            out.append(node)
            continue
        blocks = [source.blocks[b] for b in node.block_ids if b in source.blocks]
        idx = [i for i, b in enumerate(blocks)
               if _is_runin_heading(b, blocks[i + 1] if i + 1 < len(blocks) else None)]
        if len(idx) < 2:
            out.append(node)
            continue
        head = blocks[:idx[0]]
        node.block_ids = [b["id"] for b in head]
        node.n_chars = sum(len(b.get("text") or "") for b in head)
        if head:
            node.pages = sorted({b.get("page", 0) + 1 for b in head})
        out.append(node)
        for k, start in enumerate(idx):
            end = idx[k + 1] if k + 1 < len(idx) else len(blocks)
            seg = blocks[start:end]
            sub = Node(sid=f"{node.sid}-h{k + 1}",
                       title=(blocks[start].get("text") or "").strip(),
                       level=node.level + 1, page=blocks[start].get("page", 0),
                       role="subsection", block_ids=[b["id"] for b in seg],
                       n_chars=sum(len(b.get("text") or "") for b in seg),
                       pages=sorted({b.get("page", 0) + 1 for b in seg}),
                       parent=node.sid)
            node.children.append(sub.sid)
            out.append(sub)
            promoted.append({"parent": node.sid, "id": sub.sid, "title": sub.title[:90],
                             "n_chars": sub.n_chars})
    return out


def outline_markdown(nodes: Sequence[Node], rejected: Sequence[Dict]) -> str:
    lines = ["# 论文骨架（来自解析器的章节树，已剔除伪标题）", ""]
    for n in nodes:
        indent = "  " * max(0, n.level - 1)
        pages = f"p{n.pages[0]}" + (f"-{n.pages[-1]}" if len(n.pages) > 1 else "")
        lines.append(f"{indent}- **{n.title}** · `{n.sid}` · {n.role} · {pages} · "
                     f"{n.n_chars} 字符 · {len(n.block_ids)} 块")
    if rejected:
        lines += ["", "## 被剔除的伪标题", "",
                  "| id | 标题 | 页 | 理由 |", "|-|-|-|-|"]
        for r in rejected:
            lines.append(f"| `{r['id']}` | {r['title'][:60]} | p{r['page']} | {r['reason']} |")
    return "\n".join(lines)
