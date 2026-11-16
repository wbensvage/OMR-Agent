"""Copied from Ma/pdf2abc/src/pdf2abc/svg_layout.py (commit 3c25b88e), unchanged logic.

Staff / system / bar boxes from an abcm2ps page SVG (module D4 of proposal v2).

abcm2ps draws every staff as one path of five horizontal lines (``m x y h w M x y2 h w …``),
every barline as a vertical ``class="stroke" stroke-width="1"`` path whose span starts at a
staff's bottom line (``M x y v -h``), and the left connecting line of a system as a vertical path
spanning from the lowest staff's bottom line to the top staff's top line.  Coordinates are SVG
pixels (page 793.80 x 1122.66 px = A4 at 96 dpi); a PNG rendered at ``dpi`` is scaled by dpi/96.

    layout = parse_page_svg(Path("page-0001.svg"))
    layout["systems"][0]["bars"][2]  ->  {"index": 3, "x0":…, "x1":…, "y0":…, "y1":…}

Bar indices are page-local, 1-based, in reading order (systems top to bottom, bars left to
right), which is the order of measures in the page ABC.
"""

from __future__ import annotations

import re
from pathlib import Path

PATH_RE = re.compile(r"<path([^>]*?)d=\"([^\"]+)\"", re.S)
SIZE_RE = re.compile(r'<svg[^>]*width="([\d.]+)px"[^>]*height="([\d.]+)px"', re.S)
STAFF_RE = re.compile(r"^\s*m\s*([\d.-]+)\s+([\d.-]+)\s*h\s*([\d.-]+)((?:\s*M\s*[\d.-]+\s+[\d.-]+\s*h\s*[\d.-]+)+)\s*$", re.S)
VERT_RE = re.compile(r"^\s*M\s*([\d.-]+)\s+([\d.-]+)\s*v\s*([\d.-]+)\s*$", re.S)
STAFF_GAP = 6.0  # abcm2ps default line spacing in px
MIN_BAR_WIDTH = 16.0  # narrower slivers are leftovers of compound barlines
X_MERGE = 10.0   # thick/thin pairs of |] [| :| |: sit 4 to 6 px apart; no real bar is this narrow


TAG_RE = re.compile(r'<g\b([^>]*)>|</g>|<path([^>]*?)d="([^"]+)"', re.S)
_TF_RE = re.compile(r"(translate|scale)\(\s*([\d.eE+-]+)(?:[\s,]+([\d.eE+-]+))?\s*\)")


def _compose(parent: tuple[float, float, float, float], attrs: str) -> tuple[float, float, float, float]:
    """Parent affine (sx, sy, tx, ty) followed by the group's translate / scale list."""
    sx, sy, tx, ty = parent
    m = re.search(r'transform="([^"]*)"', attrs)
    if not m:
        return parent
    for op, a, b in _TF_RE.findall(m.group(1)):
        a = float(a)
        b = float(b) if b else (a if op == "scale" else 0.0)
        if op == "translate":
            tx, ty = tx + sx * a, ty + sy * b
        else:
            sx, sy = sx * a, sy * b
    return sx, sy, tx, ty


def parse_page_svg(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = SIZE_RE.search(text)
    width, height = (float(m.group(1)), float(m.group(2))) if m else (793.8, 1122.66)
    staves: list[dict] = []
    verticals: list[tuple[float, float, float, float]] = []  # x, y_top, y_bottom, stroke width
    # omr_agent fix: abcm2ps draws at scale 0.75 and wraps any other %%scale in
    # <g transform="scale(f)">; coordinates are mapped through the enclosing <g> transforms
    # (translate / scale) so that every position is in page px.  Stroke widths stay local.
    stack = [(1.0, 1.0, 0.0, 0.0)]
    for tm in TAG_RE.finditer(text):
        if tm.group(0).startswith("</g"):
            if len(stack) > 1:
                stack.pop()
            continue
        if tm.group(0).startswith("<g"):
            if not tm.group(0).endswith("/>"):
                stack.append(_compose(stack[-1], tm.group(1)))
            continue
        attrs, d = tm.group(2), tm.group(3)
        sx, sy, tx, ty = stack[-1]
        sm = STAFF_RE.match(d)
        if sm:
            x0, y_first, w = float(sm.group(1)), float(sm.group(2)), float(sm.group(3))
            ys = [y_first] + [float(v) for v in re.findall(r"M\s*[\d.-]+\s+([\d.-]+)", sm.group(4))]
            if len(ys) >= 4 and w > 50:
                ys = [sy * y + ty for y in ys]
                staves.append({"x0": sx * x0 + tx, "x1": sx * (x0 + w) + tx, "y_top": min(ys),
                               "y_bottom": max(ys), "lines": len(ys)})
            continue
        vm = VERT_RE.match(d)
        if vm:
            x, y, v = float(vm.group(1)), float(vm.group(2)), float(vm.group(3))
            sw = re.search(r'stroke-width="([\d.]+)"', attrs)
            width_px = float(sw.group(1)) if sw else 0.7
            y_top, y_bottom = (y + v, y) if v < 0 else (y, y + v)
            verticals.append((sx * x + tx, sy * y_top + ty, sy * y_bottom + ty, width_px))
    staves.sort(key=lambda s: s["y_top"])
    if not staves:
        return {"width": width, "height": height, "systems": [], "n_bars": 0, "error": "no staves"}

    # --- group staves into systems: a vertical line at the staff's left edge spanning several staves
    system_of = list(range(len(staves)))
    for x, y_top, y_bottom, _w in verticals:
        covered = [i for i, s in enumerate(staves) if abs(x - s["x0"]) < 2.0 and y_top <= s["y_top"] + 1 and y_bottom >= s["y_bottom"] - 1]
        if len(covered) > 1:
            root = min(system_of[i] for i in covered)
            for i in covered:
                system_of[i] = root
    groups: dict[int, list[int]] = {}
    for i, g in enumerate(system_of):
        groups.setdefault(g, []).append(i)
    systems = []
    for g in sorted(groups, key=lambda g: staves[groups[g][0]]["y_top"]):
        idx = groups[g]
        top, bottom = min(staves[i]["y_top"] for i in idx), max(staves[i]["y_bottom"] for i in idx)
        x0, x1 = min(staves[i]["x0"] for i in idx), max(staves[i]["x1"] for i in idx)
        # barlines: vertical strokes of width >= 1 that span at least one whole staff of this system
        xs = []
        for x, y_t, y_b, w in verticals:
            if w < 0.95 or x < x0 - 1 or x > x1 + 1:
                continue
            spans = any(y_t <= staves[i]["y_top"] + 1.5 and y_b >= staves[i]["y_bottom"] - 1.5 and (y_b - y_t) >= (staves[i]["y_bottom"] - staves[i]["y_top"]) - 1.5 for i in idx)
            if spans:
                xs.append(x)
        xs = sorted(xs)
        merged: list[float] = []
        for x in xs:
            if merged and x - merged[-1] < X_MERGE:
                continue  # keep the leftmost line of a thick/thin group as the bar end
            else:
                merged.append(x)
        # the system's left edge is not a bar end
        ends = [x for x in merged if x > x0 + 2.0]
        bars = []
        prev = x0
        for x in ends:
            if bars and x - prev < MIN_BAR_WIDTH:
                bars[-1]["x1"] = x  # a sliver between the parts of '::' or '|]' is not a bar
            else:
                bars.append({"x0": prev, "x1": x, "y0": top, "y1": bottom})
            prev = x
        systems.append({"y0": top, "y1": bottom, "x0": x0, "x1": x1, "staves": [staves[i] for i in idx], "bars": bars})
    k = 0
    for s in systems:
        for b in s["bars"]:
            k += 1
            b["index"] = k
    return {"width": width, "height": height, "systems": systems, "n_bars": k, "n_staves": len(staves)}


def bar_box_pixels(layout: dict, index: int, dpi: int = 200, pad_px: float = 0.0) -> tuple[int, int, int, int] | None:
    """Pixel box (left, top, right, bottom) of page-local bar ``index`` in a PNG rendered at ``dpi``."""

    scale = dpi / 96.0
    for s in layout["systems"]:
        for b in s["bars"]:
            if b["index"] == index:
                # include a margin above/below the staves for ledger lines, dynamics and slurs
                margin = 2.5 * STAFF_GAP * 1.5
                return (int((b["x0"] - pad_px) * scale), int((b["y0"] - margin - pad_px) * scale),
                        int((b["x1"] + pad_px) * scale), int((b["y1"] + margin + pad_px) * scale))
    return None


USE_TAG_RE = re.compile(r'<g\b([^>]*)>|</g>|<use x="([\d.-]+)" y="([\d.-]+)" xlink:href="#([^"]+)"', re.S)


def glyph_positions(path: Path, glyph: str) -> list[tuple[float, float]]:
    """Page-px positions of every ``<use xlink:href="#glyph">``, through the enclosing <g> transforms."""
    text = path.read_text(encoding="utf-8", errors="replace")
    stack = [(1.0, 1.0, 0.0, 0.0)]
    out = []
    for tm in USE_TAG_RE.finditer(text):
        g0 = tm.group(0)
        if g0.startswith("</g"):
            if len(stack) > 1:
                stack.pop()
        elif g0.startswith("<g"):
            if not g0.endswith("/>"):
                stack.append(_compose(stack[-1], tm.group(1)))
        elif tm.group(4) == glyph:
            sx, sy, tx, ty = stack[-1]
            out.append((sx * float(tm.group(2)) + tx, sy * float(tm.group(3)) + ty))
    return out
