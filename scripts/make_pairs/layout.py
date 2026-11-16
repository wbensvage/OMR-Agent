"""Systems and bars-per-system of an abcm2ps page, reconciled with the ABC barlines.

svg_layout (from pdf2abc) counts the regions between drawn barlines.  When a system starts
at a start-repeat barline (``|:``, ``::``, ``:|:``, ``||:`` - or the work itself starts with
``|:``), abcm2ps draws the repeat sign after the clef / key / time signature, so the
clef-and-key area is counted as an extra bar.  It is dropped when the ABC barline at that
position is a start-repeat and repeat dots are drawn at the phantom bar's right end.
(Note-glyph positions are not used: some ``<use>`` glyphs sit inside transformed groups.)
"""

from __future__ import annotations

import re
from pathlib import Path

from .svg_layout import glyph_positions, parse_page_svg

USE_RE = re.compile(r'<use x="([\d.-]+)" y="([\d.-]+)" xlink:href="#([^"]+)"')
NOTE_GLYPH = re.compile(r"^(hd|Hd|HD|HDD|r\d+|r00|mrest|mrep|mrep2|pshhd|pfthd|ghd|breve|longa)$")

_TAIL_BAR = re.compile(r"([|:\[\]\d]+)[\s$]*(?:%[^\n]*\n?[\s$]*)*\Z")
_HEAD_BAR = re.compile(r"\A\s*(?:\[[A-Za-z]:[^\]]*\]\s*)*([|:\[\]]+)")


def is_repeat_start(prev: str | None, cur: str) -> bool:
    tail = _TAIL_BAR.search(prev).group(1) if prev and _TAIL_BAR.search(prev) else ""
    head = _HEAD_BAR.match(cur)
    combined = tail + (head.group(1) if head else "")
    combined = combined.rstrip("0123456789[ ")
    return combined.endswith(":")


def repeat_dots(svg: Path) -> list[tuple[float, float]]:
    # page px (through <g transform>), the same frame as parse_page_svg's bar boxes
    return glyph_positions(svg, "rdots")


def page_systems(svgs: list[Path], measures: list[str]) -> tuple[list[list[int]], int]:
    """Bars per system for each page, phantom repeat bars removed; also returns #phantoms."""
    pages: list[list[int]] = []
    k = 0  # index of the first measure of the current system
    phantoms = 0
    for svg in svgs:
        layout = parse_page_svg(svg)
        glyphs = None
        systems = []
        for s in layout["systems"]:
            bars = s["bars"]
            n = len(bars)
            if n and k < len(measures) and is_repeat_start(measures[k - 1] if k else None, measures[k]):
                if glyphs is None:
                    glyphs = repeat_dots(svg)
                b = bars[0]
                y0, y1 = s["y0"] - 10, s["y1"] + 10
                if any(b["x1"] - 2 <= x <= b["x1"] + 20 and y0 <= y <= y1 for x, y in glyphs):
                    n -= 1
                    phantoms += 1
            systems.append(n)
            k += n
        pages.append(systems)
    return pages, phantoms
