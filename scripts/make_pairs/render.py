"""Rendering: ABC -> abcm2ps SVG pages -> vector A4 PDF, plus rasters for the QA checks.

abcm2ps (EasyABC build 8.14.12, the version fapvar's T3 check uses) writes one SVG per page at
96 px/inch on an A4 canvas (793.8 x 1122.66 px).  The SVG styles its lines through CSS classes
(``.stroke {stroke: currentColor}``) which MuPDF ignores (staff lines, stems and barlines would
vanish), so the styles are inlined as attributes before conversion.  MuPDF reads SVG px as pt,
so the converted page is placed, still as vectors, onto a real A4 page (595.28 x 841.89 pt).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
import numpy as np

HERE = Path(__file__).resolve().parent
FORMAT_FILE = HERE / "render.fmt"
LAYOUT_FORMAT_FILE = HERE / "layout.fmt"
A4_PT = (595.2756, 841.8898)
SVG_PX = (793.8, 1122.66)
MM_PER_PX = 210.0 / SVG_PX[0]
TIMEOUT = 120
MSG_RE = re.compile(r"^[^\n]*?:(\d+):(\d+): (error|warning): (.*)$", re.M)
LAYOUT_MSGS = ("Line overfull", "Line underfull", "Line too much shrunk")


def find_abcm2ps() -> Path:
    env = os.environ.get("OMR_ABCM2PS") or os.environ.get("FAPVAR_ABCM2PS")
    for c in [env, shutil.which("abcm2ps"), r"C:\Program Files (x86)\EasyABC\bin\abcm2ps.exe"]:
        if c and Path(c).is_file():
            return Path(c).resolve()
    raise FileNotFoundError("abcm2ps not found; set OMR_ABCM2PS")


@dataclass
class Render:
    svgs: list[Path]
    messages: list[dict]
    version: str


def abcm2ps_version(exe: Path) -> str:
    out = subprocess.run([str(exe), "-V"], capture_output=True, text=True, errors="replace")
    return (out.stdout + out.stderr).strip().splitlines()[0]


def run_abcm2ps(exe: Path, abc_text: str, workdir: Path, stem: str = "r", fmt: Path | None = None) -> Render:
    """Render ``abc_text`` in ``workdir``; returns the page SVGs and parsed diagnostics."""
    workdir = workdir.resolve()  # abcm2ps runs with cwd=workdir: every path it gets must be absolute
    fmt = (fmt or FORMAT_FILE).resolve()
    if not fmt.is_file():
        raise FileNotFoundError(fmt)  # abcm2ps would silently fall back to its defaults
    workdir.mkdir(parents=True, exist_ok=True)
    for old in workdir.glob(f"{stem}[0-9][0-9][0-9].svg"):
        old.unlink()
    src = workdir / f"{stem}.abc"
    src.write_text(abc_text, encoding="utf-8", newline="\n")
    args = [str(exe), "-v", "-F", str(fmt), "-O", f"{stem}.svg", src.name]
    try:
        cp = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            cwd=str(workdir), timeout=TIMEOUT)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"abcm2ps timed out after {TIMEOUT}s") from e
    text = "\n".join(p for p in (cp.stdout, cp.stderr) if p)
    msgs = [{"line": int(m.group(1)), "col": int(m.group(2)), "severity": m.group(3), "message": m.group(4).strip()}
            for m in MSG_RE.finditer(text)]
    svgs = sorted(workdir.glob(f"{stem}[0-9][0-9][0-9].svg"))
    if not svgs:
        raise RuntimeError(f"abcm2ps produced no pages (exit {cp.returncode}): {text[-800:]}")
    return Render(svgs, msgs, "")


def _inline_styles(svg: str) -> str:
    svg = svg.replace('class="stroke"', 'class="stroke" stroke="black" fill="none"')
    svg = svg.replace('class="fill"', 'class="fill" fill="black"')
    return svg.replace("currentColor", "black")


def svg_to_pdf(svg_path: Path, pdf_path: Path, title: str = "") -> None:
    svg = _inline_styles(svg_path.read_text(encoding="utf-8", errors="replace"))
    src = fitz.open("pdf", fitz.open(stream=svg.encode("utf-8"), filetype="svg").convert_to_pdf())
    out = fitz.open()
    page = out.new_page(width=A4_PT[0], height=A4_PT[1])
    page.show_pdf_page(page.rect, src, 0)
    out.set_metadata({"title": title, "creator": "omr_agent make_pairs (abcm2ps + PyMuPDF)", "producer": "PyMuPDF"})
    out.save(str(pdf_path), garbage=3, deflate=True)


def expanded_raster(svg_path: Path, dpi: int = 100, pad_px: float = 150.0) -> tuple[np.ndarray, float, float]:
    """Grayscale raster of the SVG on a canvas enlarged by ``pad_px`` on every side.

    Returns (image, pad in raster px, raster px per SVG px).  Anything drawn outside the page
    box shows up in the padding, which a normal page render would silently clip."""
    svg = _inline_styles(svg_path.read_text(encoding="utf-8", errors="replace"))
    w, h = SVG_PX
    svg = re.sub(r'width="[\d.]+px" height="[\d.]+px"',
                 f'width="{w + 2 * pad_px:.2f}px" height="{h + 2 * pad_px:.2f}px" '
                 f'viewBox="{-pad_px:.2f} {-pad_px:.2f} {w + 2 * pad_px:.2f} {h + 2 * pad_px:.2f}"', svg, count=1)
    doc = fitz.open("pdf", fitz.open(stream=svg.encode("utf-8"), filetype="svg").convert_to_pdf())
    scale = dpi / 96.0
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY, alpha=False)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    return img, pad_px * scale, scale


def pdf_preview(pdf_path: Path, png_path: Path, dpi: int = 110) -> None:
    doc = fitz.open(str(pdf_path))
    doc[0].get_pixmap(dpi=dpi).save(str(png_path))


def pdf_info(pdf_path: Path) -> dict:
    doc = fitz.open(str(pdf_path))
    r = doc[0].rect
    return {"pages": len(doc), "width_mm": round(r.width / 72 * 25.4, 2), "height_mm": round(r.height / 72 * 25.4, 2)}


def scratch_dir(root: Path) -> Path:
    d = root / f"_tmp-{uuid.uuid4().hex[:12]}"
    d.mkdir(parents=True)
    return d
