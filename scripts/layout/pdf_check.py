"""Does the MusicXML layout (``<print new-system/new-page>``) equal the layout of the real PDF?

MuseScore prints the measure number at the start of every system (left margin).  For each
RomanticGold work, the measure numbers that start a system in the raw ``*.mxl`` are compared with
the numbers printed at the left margin of the raw ``*.pdf`` (same MuseScore source).

Verdict per work:
  agree         the PDF prints system numbers and (almost) every MusicXML system start is among them
  disagree      the PDF prints system numbers but many MusicXML system starts are not printed:
                the MusicXML layout is MuseScore's layout of that file, not the layout of this PDF
  unverifiable  the PDF prints too few system numbers to compare (checked by eye instead)

Run (base Anaconda, needs PyMuPDF):
    python -m layout.pdf_check --raw <fapvar>/data/RomanticGold/raw --manifest ../data/Romantic/full_abc/layout_manifest.jsonl
It writes the verdict into every RomanticGold record of the layout manifest (``pdf_layout_check``).
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

import fitz  # PyMuPDF

LEFT = 0.12      # printed system numbers sit in the left 12 % of the page
TOP_PT = 40      # skip running headers


def mxl_system_starts(mxl: Path) -> tuple[list[str], int]:
    z = zipfile.ZipFile(mxl)
    name = [n for n in z.namelist() if n.endswith(".xml") and not n.startswith("META")][0]
    part1 = z.read(name).decode("utf-8", "ignore").split("</part>")[0]
    starts, pages = [], 1
    for i, m in enumerate(re.finditer(r'<measure[^>]*number="([^"]+)"(.*?)</measure>', part1, re.S)):
        if i == 0 or re.search(r'new-(system|page)="yes"', m.group(2)):
            starts.append(m.group(1))
        pages += 'new-page="yes"' in m.group(2)
    return starts, pages


def pdf_left_numbers(pdf: Path) -> tuple[list[str], int]:
    doc = fitz.open(pdf)
    out = []
    for page in doc:
        w = page.rect.width
        for x0, y0, _x1, _y1, word, *_ in page.get_text("words"):
            if re.fullmatch(r"\d+", word) and x0 < LEFT * w and y0 > TOP_PT:
                out.append(word)
    return out, len(doc)


def check_work(work_dir: Path) -> dict:
    """All same-stem (mxl, pdf) pairs of the work; one verdict if they agree, else 'mixed'."""
    pairs = [m for m in sorted(work_dir.glob("*.mxl")) if m.with_suffix(".pdf").is_file()]
    if not pairs:
        return {"verdict": "unverifiable", "why": "no raw mxl + pdf pair"}
    per = {m.name: check_pair(m) for m in pairs}
    verdicts = {v["verdict"] for v in per.values()}
    out = {"verdict": verdicts.pop() if len(verdicts) == 1 else "mixed"}
    out.update(next(iter(per.values())) if len(per) == 1 else {"files": per})
    out["verdict"] = out["verdict"] if len(per) == 1 else ("mixed" if len({v["verdict"] for v in per.values()}) > 1
                                                           else next(iter(per.values()))["verdict"])
    return out


def check_pair(mxl: Path) -> dict:
    starts, mxl_pages = mxl_system_starts(mxl)
    printed, pdf_pages = pdf_left_numbers(mxl.with_suffix(".pdf"))
    ms = set(starts[1:])                  # the very first system has no printed number
    ps = set(printed)
    missing = len(ms - ps)
    rec = {"mxl_systems": len(starts), "mxl_pages": mxl_pages, "pdf_pages": pdf_pages,
           "pdf_printed_numbers": len(printed), "mxl_starts_not_printed": missing}
    if len(printed) < 0.5 * max(1, len(ms)):
        rec["verdict"] = "unverifiable"
    elif missing <= max(2, 0.15 * len(ms)):
        rec["verdict"] = "agree"
    else:
        rec["verdict"] = "disagree"
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, required=True, help="fapvar/data/RomanticGold/raw")
    ap.add_argument("--manifest", type=Path, required=True, help="data/Romantic/full_abc/layout_manifest.jsonl")
    a = ap.parse_args(argv)
    recs = [json.loads(line) for line in a.manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    cache: dict[str, dict] = {}
    for r in recs:
        parts = r["file"].split("/")
        if parts[0] != "RomanticGold":
            r["pdf_layout_check"] = {"verdict": "n/a", "why": "TAVERN raw PDFs are IMSLP editions, layout is Sibelius'"}
            continue
        work = "/".join(parts[1:-1])
        if work not in cache:
            cache[work] = check_work(a.raw / work)
            print(work, cache[work])
        r["pdf_layout_check"] = cache[work]
    a.manifest.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8",
                          newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
