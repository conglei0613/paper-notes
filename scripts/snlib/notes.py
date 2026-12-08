"""notes.py -- the note contract: what a note row is, and how it is loaded.

One row = one atomic, addressable note. That is the unit a reader searches, a
reviewer checks, and a later writer reuses. Rows are deliberately small: a
section note says one thing about one field (purpose / method / result /
conclusion), not "everything about Methods".

    {"id":"n006","kind":"section","ref":"sec-2","field":"method",
     "text":"...","anchors":["p2b14","p2b15"],"verify":"auto"}

`anchors` are the parser's block ids (`p<page>b<block>`, page 0-based), so every
note is one lookup away from a bbox, a page and the original sentence.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

KINDS = {"section", "card", "knowledge"}
VERIFY_MODES = {"auto", "human"}

REQUIRED_FIELDS = {"kind", "ref", "text"}


@dataclass
class Note:
    id: str
    kind: str
    ref: str
    text: str
    anchors: List[str] = field(default_factory=list)
    field_name: str = ""
    verify: str = "auto"
    term: str = ""
    ntype: str = ""
    page: Optional[int] = None
    raw: Dict = field(default_factory=dict)

    def as_dict(self) -> Dict:
        return {
            "id": self.id, "kind": self.kind, "ref": self.ref,
            "field": self.field_name, "text": self.text,
            "anchors": self.anchors, "verify": self.verify,
            "term": self.term, "type": self.ntype,
            "page": self.page,
        }


class NoteError(ValueError):
    pass


def load_notes(path: Path) -> List[Note]:
    path = Path(path)
    if not path.exists():
        return []
    out: List[Note] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise NoteError(f"{path.name}:{lineno} 不是合法 JSON：{exc}") from exc
        missing = REQUIRED_FIELDS - set(raw)
        if missing:
            raise NoteError(f"{path.name}:{lineno} 缺少字段 {sorted(missing)}")
        kind = raw["kind"]
        if kind not in KINDS:
            raise NoteError(f"{path.name}:{lineno} kind={kind!r} 不在 {sorted(KINDS)}")
        anchors = raw.get("anchors") or []
        if isinstance(anchors, str):
            anchors = [a.strip() for a in anchors.split(",") if a.strip()]
        out.append(Note(
            id=raw.get("id") or f"n{lineno:03d}", kind=kind, ref=raw["ref"],
            text=(raw["text"] or "").strip(), anchors=anchors,
            field_name=raw.get("field") or raw["ref"], verify=raw.get("verify", "auto"),
            term=raw.get("term") or "", ntype=raw.get("type") or "",
            page=raw.get("page"), raw=raw))
    return out


def save_notes(path: Path, notes: Sequence[Note]) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for n in notes:
            fh.write(json.dumps(n.as_dict(), ensure_ascii=False) + "\n")


def load_schema(path: Path) -> Dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data


def quotes_in(text: str) -> List[str]:
    """Quoted spans that must be verbatim from the paper."""
    found = re.findall(r"「(.+?)」", text) + re.findall(r"“(.+?)”", text)
    return [q.strip() for q in found if q.strip()]


def numbers_in(text: str) -> List[str]:
    """Pull numbers out, treating `10^3`, `10³` and `103` as the same token.

    Papers mix superscripts with plain text ("2.82 × 103 particles/mL"), so a
    note that writes `10^3` must still be grounded by an anchor that spells it
    `103`. Without this fold every exponent would look like an invented number.
    """
    sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
    flat = text.translate(sup).replace("^", "")
    return [n.replace(" ", "") for n in re.findall(r"(?<![A-Za-z0-9])\d+(?:[.,]\d+)*", flat)]
