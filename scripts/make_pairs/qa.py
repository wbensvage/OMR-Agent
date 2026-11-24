"""Per-page geometric / diagnostic checks of a standalone page render.

Hard checks (a page failing any of them is not a valid pair):
  single_page      the page ABC alone renders to exactly one page
  bars_match       systems and bars-per-system of that render == the planned layout
  no_new_errors    no abcm2ps message that the whole-work render did not already have, and
                   no 'Line too much shrunk' (notes squeezed together)
  inside_page      no ink outside the A4 page box (checked on an enlarged canvas) and every ink
                   pixel at least MIN_EDGE_MM from the paper edge
  systems_apart    between two consecutive systems there is a band of completely empty rows at
                   least MIN_GAP_MM high: a straight horizontal line separates every two systems
  staff_height     staff height inside [STAFF_MM_MIN, STAFF_MM_MAX]
Soft flags (recorded, pages kept, all looked at by eye during QA):
  overfull         abcm2ps 'Line overfull' (accepted as harmless in fapvar R66)
  tight_systems    empty band between systems < TIGHT_MM (but >= MIN_GAP_MM)
  staves_bridged   ink connects the two staves of a system (barlines excluded): a cross-staff
                   beam / stem / slur, or a real collision of upper- and lower-staff notes
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .render import MM_PER_PX, SVG_PX, expanded_raster
from .svg_layout import parse_page_svg

MIN_EDGE_MM = 5.0
STAFF_MM_MIN, STAFF_MM_MAX = 5.5, 8.0
MIN_GAP_MM = 1.0  # empty band between two systems (hard)
TIGHT_MM = 1.5   # soft flag below this
INK = 160  # gray level below which a pixel counts as ink
DPI = 100


def _blank_band(rows_ink: np.ndarray) -> int:
    """Longest run of empty rows."""
    best = cur = 0
    for v in rows_ink:
        cur = 0 if v else cur + 1
        best = max(best, cur)
    return best


def _connects(region: np.ndarray) -> bool:
    """True if ink connects the first row to the last row (8-connected flood fill)."""
    cur = region[0].copy()
    reach = np.zeros_like(region)
    reach[0] = cur
    changed = True
    while changed:
        grown = reach.copy()
        grown[1:] |= reach[:-1]
        grown[:-1] |= reach[1:]
        grown[:, 1:] |= reach[:, :-1]
        grown[:, :-1] |= reach[:, 1:]
        grown[1:, 1:] |= reach[:-1, :-1]
        grown[1:, :-1] |= reach[:-1, 1:]
        grown &= region
        changed = bool((grown != reach).any())
        reach = grown
    return bool(reach[-1].any())


def check_page(svg: Path, planned_systems: list[int], got: list[int], n_svgs: int, page_msgs: list[dict],
               full_msgs: list[dict], *, rasterizer=None) -> dict:
    """``got``: bars per system of this render (layout.page_systems, phantom bars removed)."""
    layout = parse_page_svg(svg)
    hard: dict[str, bool] = {}
    soft: list[str] = []
    info: dict = {"bars_per_system": got}

    hard["single_page"] = n_svgs == 1
    hard["bars_match"] = got == planned_systems

    full_texts = {m["message"] for m in full_msgs}
    new = sorted({m["message"] for m in page_msgs if m["message"] not in full_texts
                  and not m["message"].startswith(("Line overfull", "Line underfull"))})
    shrunk = any(m["message"].startswith("Line too much shrunk") for m in page_msgs)
    hard["no_new_errors"] = not new and not shrunk
    if new:
        info["new_messages"] = new[:10]
    if any(m["message"].startswith("Line overfull") for m in page_msgs):
        soft.append("overfull")

    rasterize = expanded_raster if rasterizer is None else rasterizer
    img, pad, scale = rasterize(svg, dpi=DPI)
    ink = img < INK
    h, w = ink.shape
    inner = ink[int(round(pad)): h - int(round(pad)), int(round(pad)): w - int(round(pad))]
    outside = int(ink.sum() - inner.sum())
    ys, xs = np.nonzero(inner)
    mm_per_rpx = MM_PER_PX / scale
    if len(ys):
        ih, iw = inner.shape
        edges = {"top": ys.min() * mm_per_rpx, "bottom": (ih - 1 - ys.max()) * mm_per_rpx,
                 "left": xs.min() * mm_per_rpx, "right": (iw - 1 - xs.max()) * mm_per_rpx}
    else:
        edges = {"top": 0, "bottom": 0, "left": 0, "right": 0}
    info["edge_mm"] = {k: round(float(v), 1) for k, v in edges.items()}
    info["ink_outside_px"] = outside
    info["fill"] = round(float((ys.max() - ys.min()) / inner.shape[0]), 3) if len(ys) else 0.0
    hard["inside_page"] = outside == 0 and min(edges.values()) >= MIN_EDGE_MM

    # systems apart: rows strictly between the bottom staff line of system i and the top staff
    # line of system i+1 must contain an empty band
    gaps = []
    systems = layout["systems"]
    for a, b in zip(systems, systems[1:]):
        y0 = int(np.ceil((a["y1"] + 1) * scale)) + int(round(pad))
        y1 = int(np.floor((b["y0"] - 1) * scale)) + int(round(pad))
        band = ink[y0:y1, :].any(axis=1) if y1 > y0 else np.array([True])
        gaps.append(round(_blank_band(band) * mm_per_rpx, 2))
    info["system_gaps_mm"] = gaps
    hard["systems_apart"] = all(g >= MIN_GAP_MM for g in gaps)
    if any(MIN_GAP_MM <= g < TIGHT_MM for g in gaps):
        soft.append("tight_systems")

    # staves of one system joined by ink (barlines removed): a real collision, or a
    # legitimate cross-staff beam / stem / slur -> soft flag, reviewed by eye
    bridged = 0
    for s in systems:
        st = sorted(s["staves"], key=lambda t: t["y_top"])
        for a, b in zip(st, st[1:]):
            y0 = int(round(a["y_bottom"] * scale + pad))
            y1 = int(round(b["y_top"] * scale + pad)) + 1
            x0 = int(np.ceil((s["x0"] + 4) * scale + pad))  # skip brace / system line
            x1 = int(np.floor(s["x1"] * scale + pad))
            if y1 - y0 < 3:
                bridged += 1
                continue
            region = ink[y0:y1, x0:x1].copy()
            full = region[1:-1].all(axis=0)  # barlines run through the whole gap
            full = full | np.roll(full, 1) | np.roll(full, -1)
            region[:, full] = False
            if _connects(region):
                bridged += 1
    if bridged:
        soft.append("staves_bridged")
    info["staves_bridged"] = bridged

    heights = [(t["y_bottom"] - t["y_top"]) * MM_PER_PX for s in systems for t in s["staves"]]
    info["staff_height_mm"] = round(float(np.median(heights)), 2) if heights else None
    hard["staff_height"] = bool(heights) and all(STAFF_MM_MIN <= x <= STAFF_MM_MAX for x in heights)

    return {"hard": hard, "soft": soft, "info": info, "ok": all(hard.values())}
