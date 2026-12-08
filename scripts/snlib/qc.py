"""qc.py -- pictures that make the note's backbone and its gaps visible.

  fig1_section_map      one bar per section (length = characters), coloured by role
  fig2_anchor_coverage  characters per section vs number of notes: gaps show up
  fig3_page_overlay     section blocks drawn on the rendered page (proves the tree
                        points at real regions, including the rejected pseudo-headings)
  fig4_note_mix         how many notes per kind / field
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simsun.ttc", r"C:\Windows\Fonts\simhei.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
ROLE_COLOUR = {
    "title": (219, 39, 119), "abstract": (37, 99, 235), "introduction": (99, 102, 241),
    "results": (22, 163, 74), "discussion": (217, 119, 6), "methods": (124, 58, 237),
    "data_availability": (107, 114, 128), "code_availability": (107, 114, 128),
    "references": (100, 116, 139), "acknowledgements": (120, 113, 108),
    "competing_interests": (120, 113, 108), "additional_info": (120, 113, 108),
    "section": (14, 165, 233), "subsection": (13, 148, 136),
}


def find_cjk_font(explicit: Optional[str] = None) -> Optional[str]:
    if explicit and Path(explicit).exists():
        return explicit
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return p
    return None


def _fitz():
    try:
        import pymupdf
        return pymupdf
    except Exception:
        try:
            import fitz
            return fitz
        except Exception:
            return None


def render_page(pdf: Path, page_1based: int, out_png: Path, dpi: int = 110) -> Optional[Path]:
    fitz = _fitz()
    if fitz is not None:
        try:
            doc = fitz.open(str(pdf))
            if 0 <= page_1based - 1 < doc.page_count:
                doc[page_1based - 1].get_pixmap(dpi=dpi).save(str(out_png))
                doc.close()
                return out_png
            doc.close()
        except Exception:
            pass
    exe = shutil.which("pdftoppm")
    if exe:
        with tempfile.TemporaryDirectory() as td:
            stem = Path(td) / "p"
            subprocess.run([exe, "-f", str(page_1based), "-l", str(page_1based),
                            "-r", str(dpi), "-png", "-singlefile", str(pdf), str(stem)],
                           capture_output=True)
            produced = stem.with_suffix(".png")
            if produced.exists():
                shutil.copy(produced, out_png)
                return out_png
    return None


def section_map(out_png: Path, nodes: Sequence, rejected: Sequence[Dict]) -> Optional[Path]:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    fp = find_cjk_font()
    f_t = ImageFont.truetype(fp, 19) if fp else None
    f_l = ImageFont.truetype(fp, 13) if fp else None
    rows = [n for n in nodes if n.n_chars > 0]
    height = max(320, 46 + len(rows) * 26 + 60)
    W = 900
    img = Image.new("RGB", (W, height), "white")
    d = ImageDraw.Draw(img)
    d.text((16, 12), "章节骨架与篇幅 / section skeleton (bar = characters)", fill=(17, 24, 39), font=f_t)
    maxc = max((n.n_chars for n in rows), default=1) or 1
    y = 46
    for n in rows:
        colour = ROLE_COLOUR.get(n.role, (14, 165, 233))
        label = f"{'  ' * max(0, n.level - 1)}{n.title[:38]}"
        d.text((16, y), label, fill=(31, 41, 55), font=f_l)
        x0 = 330
        w = (W - x0 - 130) * (n.n_chars / maxc)
        d.rectangle([x0, y + 2, x0 + max(2, w), y + 16], fill=colour)
        d.text((x0 + max(2, w) + 6, y), f"{n.n_chars}", fill=(107, 114, 128), font=f_l)
        d.text((x0 + 6, y + 1), n.role, fill=(255, 255, 255), font=None)
        y += 26
    if rejected:
        y += 8
        d.text((16, y), f"已剔除伪标题 {len(rejected)} 个（图内标签/句子碎片）",
               fill=(180, 83, 9), font=f_l)
        for r in rejected[:6]:
            y += 18
            d.text((32, y), f"- p{r['page']} {r['title'][:56]} — {r['reason'][:40]}",
                   fill=(180, 83, 9), font=f_l)
    img.save(out_png)
    return out_png


def anchor_coverage(out_png: Path, nodes: Sequence, notes: Sequence) -> Optional[Path]:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    fp = find_cjk_font()
    f_t = ImageFont.truetype(fp, 19) if fp else None
    f_l = ImageFont.truetype(fp, 13) if fp else None
    counts: Dict[str, int] = {}
    anchors: Dict[str, set] = {}
    for n in notes:
        if n.kind == "section":
            counts[n.ref] = counts.get(n.ref, 0) + 1
            anchors.setdefault(n.ref, set()).update(n.anchors)
    rows = [n for n in nodes if n.n_chars > 0]
    height = max(320, 46 + len(rows) * 24 + 30)
    W = 900
    img = Image.new("RGB", (W, height), "white")
    d = ImageDraw.Draw(img)
    d.text((16, 12), "章节覆盖：篇幅 vs 笔记数 vs 锚点数", fill=(17, 24, 39), font=f_t)
    maxc = max((n.n_chars for n in rows), default=1) or 1
    y = 46
    for n in rows:
        d.text((16, y), f"{'  ' * max(0, n.level - 1)}{n.title[:34]}", fill=(31, 41, 55), font=f_l)
        x0, wmax = 300, 380
        w = wmax * (n.n_chars / maxc)
        d.rectangle([x0, y + 3, x0 + max(2, w), y + 15], fill=(229, 231, 235))
        k = counts.get(n.sid, 0)
        a = len(anchors.get(n.sid, ()))
        colour = (220, 38, 38) if (n.n_chars >= 300 and k == 0 and
                                   n.role in ("results", "discussion", "methods", "abstract")) \
            else (22, 163, 74) if k else (156, 163, 175)
        d.rectangle([x0, y + 3, x0 + max(2, w), y + 15], outline=colour, width=2)
        d.text((x0 + wmax + 10, y), f"{k} 笔记 / {a} 锚点", fill=colour, font=f_l)
        y += 24
    d.text((16, height - 22), "红框 = 该章节正文 ≥300 字符但没有任何笔记（缺口）",
           fill=(107, 114, 128), font=f_l)
    img.save(out_png)
    return out_png


def page_overlay(pdf: Path, page_png: Path, nodes: Sequence, page_1based: int,
                 out_png: Path, dpi: int = 110, source=None) -> Optional[Path]:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    fp = find_cjk_font()
    img = Image.open(page_png).convert("RGB")
    d = ImageDraw.Draw(img)
    k = dpi / 72.0
    f_l = ImageFont.truetype(fp, 13) if fp else None
    if source is None:
        img.save(out_png)
        return out_png
    for n in nodes:
        blocks = [source.blocks[b] for b in n.block_ids
                  if b in source.blocks and int(source.blocks[b].get("page", 0)) + 1 == page_1based]
        if not blocks:
            continue
        colour = ROLE_COLOUR.get(n.role, (14, 165, 233))
        x0 = min(b["bbox"][0] for b in blocks) * k
        y0 = min(b["bbox"][1] for b in blocks) * k
        x1 = max(b["bbox"][2] for b in blocks) * k
        y1 = max(b["bbox"][3] for b in blocks) * k
        d.rectangle([x0, y0, x1, y1], outline=colour, width=2)
        d.text((x0 + 2, max(0, y0 - 15)), f"{n.role}:{n.sid}", fill=colour, font=f_l)
    img.save(out_png)
    return out_png


def note_mix(out_png: Path, notes: Sequence) -> Optional[Path]:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    fp = find_cjk_font()
    f_t = ImageFont.truetype(fp, 19) if fp else None
    f_l = ImageFont.truetype(fp, 13) if fp else None
    counts: Dict[str, int] = {}
    for n in notes:
        key = f"{n.kind}:{n.field_name}" if n.kind != "section" else f"section:{n.field_name}"
        counts[key] = counts.get(key, 0) + 1
    rows = sorted(counts.items(), key=lambda kv: -kv[1])
    W, H = 760, max(240, 50 + len(rows) * 24 + 30)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((16, 12), "笔记类型分布 / notes by kind:field", fill=(17, 24, 39), font=f_t)
    maxv = max((v for _, v in rows), default=1)
    y = 48
    for label, v in rows:
        d.text((16, y), label[:34], fill=(31, 41, 55), font=f_l)
        w = (W - 300 - 60) * (v / maxv)
        d.rectangle([300, y + 2, 300 + max(2, w), y + 15], fill=(15, 118, 110))
        d.text((300 + max(2, w) + 6, y), str(v), fill=(107, 114, 128), font=f_l)
        y += 24
    img.save(out_png)
    return out_png
