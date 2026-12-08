"""source.py -- the ONLY place this skill touches the PDF.

Design rule of this skill
-------------------------
Layout analysis belongs to `pdf-paper-parser` (文献提取skill). This skill never
opens a PDF to read text and never guesses reading order. It reads
`<name>.parsed.json` and, when that file is missing, it *calls* the parser and
then reads the result.

That keeps exactly one extraction layer in the system: fix a column bug once,
in the parser, and every downstream translation inherits the fix.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PARSER_SCRIPT = "scripts/parse_pdf.py"
PARSER_HINTS = (
    "文献提取skill", "pdf-paper-parser", "paper-parser", "paper_parser",
    "pdf_paper_parser", "文献提取", "extract-skill",
)
EXIT_MEANING = {
    0: "success", 2: "partial", 3: "cannot_determine / refused", 4: "input error",
}


class ParserNotFound(RuntimeError):
    pass


class ParseFailed(RuntimeError):
    pass


@dataclass
class ParseRun:
    parsed_json: Path
    parser_dir: Path
    parser_filter: str          # how the parser was located
    exit_code: int
    status: str
    stdout: str


# --------------------------------------------------------------------------
# locating the parser
# --------------------------------------------------------------------------
def find_parser(explicit: Optional[str] = None) -> Tuple[Path, str]:
    """Return (parser_dir, how_it_was_found). Deterministic search order."""
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if (p / PARSER_SCRIPT).exists():
            return p, "explicit --parser-dir"
        if p.name == "parse_pdf.py":
            return p.parent.parent, "explicit --parser-script"
        raise ParserNotFound(f"--parser-dir 指向的目录里没有 {PARSER_SCRIPT}: {p}")

    env = os.environ.get("PAPER_PARSER_DIR")
    if env:
        p = Path(env).expanduser().resolve()
        if (p / PARSER_SCRIPT).exists():
            return p, "env PAPER_PARSER_DIR"

    here = Path(__file__).resolve()
    candidates: List[Path] = []
    # A pinned copy of the parser can ship inside this skill so the package is
    # installable on its own. Order matters: explicit flag > env > sibling
    # installation > vendored copy > platform skill roots.
    skill_root = here.parents[2] if len(here.parents) > 2 else here.parent
    vendored = skill_root / "vendor" / "pdf-paper-parser"
    for base in [here.parents[2], here.parents[1], Path.cwd(), *Path.cwd().parents][:6]:
        for hint in PARSER_HINTS:
            candidates.append(base / hint)
        # also accept any sibling directory that contains the script
        try:
            for child in base.iterdir():
                if child.is_dir() and (child / PARSER_SCRIPT).exists():
                    candidates.append(child)
        except (PermissionError, OSError):
            pass
    for c in candidates:
        if (c / PARSER_SCRIPT).exists():
            return c.resolve(), f"sibling search ({c.name})"

    if (vendored / PARSER_SCRIPT).exists():
        return vendored.resolve(), "vendored copy inside this skill"

    for base in ("/app/skills", "/skills", str(Path.home() / ".claude" / "skills")):
        root = Path(base)
        if not root.exists():
            continue
        for child in root.iterdir():
            if (child / PARSER_SCRIPT).exists():
                return child.resolve(), f"skills root ({child.name})"

    raise ParserNotFound(
        "找不到文献提取 Skill（pdf-paper-parser）。三种办法任选其一：\n"
        "  1) --parser-dir <文献提取skill 目录>\n"
        "  2) 设置环境变量 PAPER_PARSER_DIR\n"
        "  3) 先生成/提供 <name>.parsed.json，用 --parsed 直接读")


def parser_capabilities(parser_dir: Path) -> Dict:
    """Probe what this parser build supports instead of assuming a version."""
    caps = {"dir": str(parser_dir), "has_pages": False, "has_max_pages": False,
            "version": None, "python": sys.executable}
    script = parser_dir / PARSER_SCRIPT
    try:
        help_txt = subprocess.run([sys.executable, str(script), "--help"],
                                  capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=180).stdout
        caps["has_max_pages"] = "--max-pages" in help_txt
        caps["has_pages"] = "--pages" in help_txt
    except Exception as exc:                                  # pragma: no cover
        caps["help_error"] = str(exc)[:200]
    try:
        out = subprocess.run([sys.executable, str(script), "--version-check"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=180).stdout.strip()
        if out.startswith("{"):
            caps["version"] = json.loads(out)
    except Exception as exc:                                  # pragma: no cover
        caps["version_error"] = str(exc)[:200]
    return caps


# --------------------------------------------------------------------------
# running the parser
# --------------------------------------------------------------------------
def _page_filter(pages: Optional[str]) -> Tuple[int, int]:
    """'1-2' -> (1, 2) inclusive, 1-based. Empty/garbage falls back to (1, 1)."""
    if not pages:
        return 1, 1
    txt = str(pages).replace("–", "-").replace("~", "-").replace(" ", "")
    if "-" in txt:
        a, _, b = txt.partition("-")
        try:
            start, end = int(a), int(b or a)
        except ValueError:
            return 1, 1
    else:
        try:
            start = end = int(txt)
        except ValueError:
            return 1, 1
    if start > end:
        start, end = end, start
    return max(1, start), max(1, end)


def page_window(pages: Optional[str]) -> Tuple[int, int, int]:
    """Return (first_page_1based, last_page_1based, parser_max_pages)."""
    start, end = _page_filter(pages)
    # the parser only knows "parse from page 0 up to N", so we parse through
    # `end` and drop the leading pages when building units
    return start, end, end


def ensure_parsed(pdf: Path, pages: Optional[str], work: Path,
                  parser_dir: Optional[str] = None,
                  parsed_path: Optional[str] = None,
                  extra_args: Optional[List[str]] = None) -> ParseRun:
    """Use an existing parsed.json if given, else run the parser once."""
    work = Path(work)
    (work / "00_parse").mkdir(parents=True, exist_ok=True)

    if parsed_path:
        p = Path(parsed_path).expanduser().resolve()
        if not p.exists():
            raise ParseFailed(f"--parsed 指定的文件不存在: {p}")
        return ParseRun(parsed_json=p, parser_dir=Path("."), parser_filter="provided",
                        exit_code=0, status=_peek_status(p), stdout="")

    pdf = Path(pdf).expanduser().resolve()
    if not pdf.exists():
        raise ParseFailed(f"PDF 不存在: {pdf}")

    pdir, how = find_parser(parser_dir)
    caps = parser_capabilities(pdir)
    start, end, max_pages = page_window(pages)
    outdir = work / "00_parse"

    cmd = [sys.executable, str(pdir / PARSER_SCRIPT), str(pdf),
           "--out", str(outdir), "--quiet", "--md-style", "both"]
    # No page range given = parse the WHOLE document. A summary skill that
    # silently reads only page 1 produces a confidently wrong skeleton.
    if pages:
        if caps.get("has_pages"):
            cmd += ["--pages", f"{start}-{end}"]
        elif caps.get("has_max_pages"):
            cmd += ["--max-pages", str(max_pages)]
    if extra_args:
        cmd += extra_args

    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode not in (0, 2):          # 3 = cannot_determine, 4 = input error
        raise ParseFailed(
            f"解析器返回 {proc.returncode}（{EXIT_MEANING.get(proc.returncode, '未知')}）。\n"
            f"命令: {' '.join(cmd)}\nstdout: {proc.stdout[-800:]}\nstderr: {proc.stderr[-800:]}")

    produced = sorted(outdir.glob("*.parsed.json"))
    if not produced:
        raise ParseFailed(f"解析器没有产出 parsed.json：{outdir}")
    parsed = max(produced, key=lambda p: p.stat().st_mtime)
    return ParseRun(parsed_json=parsed, parser_dir=pdir, parser_filter=how,
                    exit_code=proc.returncode, status=_peek_status(parsed),
                    stdout=proc.stdout[-2000:])


def _peek_status(path: Path) -> str:
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d.get("parse_status", {}).get("status", "unknown")
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
# reading it
# --------------------------------------------------------------------------
@dataclass
class Source:
    parsed: Dict
    parsed_path: Path
    blocks: Dict[str, Dict]          # block_id -> block
    blocks_by_page: Dict[int, List[Dict]]
    figures: Dict[str, Dict]
    sections: Dict[str, Dict]
    tables: Dict[str, Dict]

    @property
    def status(self) -> str:
        return self.parsed.get("parse_status", {}).get("status", "unknown")

    @property
    def uncertainties(self) -> List[Dict]:
        return self.parsed.get("uncertainties", []) or []

    @property
    def schema_version(self) -> str:
        return str(self.parsed.get("schema_version", "?"))

    @property
    def parser_name(self) -> str:
        return str(self.parsed.get("parser", "?"))

    @property
    def document(self) -> Dict:
        return self.parsed.get("document", {}) or {}


def load_source(parsed_json: Path) -> Source:
    data = json.loads(Path(parsed_json).read_text(encoding="utf-8"))
    for key in ("flow", "blocks"):
        if key not in data:
            raise ParseFailed(f"parsed.json 缺少必需字段 '{key}'：{parsed_json}")
    blocks = {}
    by_page: Dict[int, List[Dict]] = {}
    for b in data["blocks"]:
        bid = b.get("id")
        if not bid:
            continue
        blocks[bid] = b
        by_page.setdefault(int(b.get("page", 0)), []).append(b)
    figures = {f.get("id"): f for f in data.get("figures", []) or [] if f.get("id")}
    sections = {s.get("id"): s for s in data.get("sections", []) or [] if s.get("id")}
    tables = {t.get("id"): t for t in data.get("tables", []) or [] if t.get("id")}
    return Source(parsed=data, parsed_path=Path(parsed_json), blocks=blocks,
                  blocks_by_page=by_page, figures=figures, sections=sections,
                  tables=tables)
