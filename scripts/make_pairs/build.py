"""Build single-page (PDF, ABC) pairs from whole-section ABC files.

    python -m make_pairs.build --src data/Romantic/full_abc --out data/Romantic/processed_pairs \
        --prefix R [--only <substring>] [--limit N] [--workers 8] [--previews qa_previews]

(run from omr_agent/scripts, or put omr_agent/scripts on PYTHONPATH)

Per unit (one NN-full.abc):
 1. text-only header fields (T:, C:, ...) are dropped; music is never changed;
 2. layout: render the whole section with abcm2ps (A4, render.fmt), read systems and
    bars-per-system from the SVG barlines, write those system breaks as ``$`` (R66 style) and
    render again until the layout is a fixed point; pages = abcm2ps' page breaks;
 3. page ABC = header (+ current key / meter / unit / clefs on continuation pages) + the
    page's measures (+ staff-offset / tuplet state prefix) + boundary completion (pdf2abc
    page_boundary: dangling slurs / hairpins / 8va closed, tie into next page dropped);
 4. page PDF = the standalone render of exactly that page ABC; checks in qa.py;
 5. round trip: undo completion, prefix and ``$`` and join -> must equal the source measures.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import re
import shutil
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from .abc_pages import (PagePlan, PaginationError, build_page, clean_preamble, norm_measure,
                        parse_abc, unpage)
from .boundary import complete_page, strip_completions
from .qa import check_page
from .render import (FORMAT_FILE, LAYOUT_FORMAT_FILE, abcm2ps_version, find_abcm2ps, pdf_info, pdf_preview, run_abcm2ps,
                     scratch_dir, svg_to_pdf)
from .layout import page_systems

MAX_LAYOUT_PASSES = 4


def _layout(svgs, measures) -> list[list[int]]:
    return page_systems(svgs, list(measures))[0]


def _plan_from_layout(pages: list[list[int]]) -> tuple[list[tuple[int, int]], list[int], list[list[int]]]:
    ranges, ends, cur = [], [], 0
    for systems in pages:
        start = cur + 1
        for n in systems:
            cur += n
            ends.append(cur)
        ranges.append((start, cur))
    return ranges, ends, pages


SPACINGS = [None, 60, 76, 92]  # abcm2ps staffsep (pt) tried in turn; None = abcm2ps default (46pt)
SPACING_CHECKS = {"systems_apart", "single_page"}
# (right-margin slack of the pagination pass in cm, scale) tried in turn: the slack keeps
# continuation pages from 'too much shrunk'; without it, or at a smaller scale, very wide
# measures still fit on one system
VARIANTS = [(0.6, 0.75), (1.2, 0.75), (0.0, 0.75), (0.6, 0.68)]


# Source layout (the `$` in the gold file are the real system breaks): systems are never changed.
# Tried in turn: source page breaks, then abcm2ps page filling ("reflowed"); scale shrinks only
# when a source system is too wide for A4 (staff height stays >= 5.5 mm: 0.66 -> 5.59 mm).
SOURCE_SCALES = [0.75, 0.70, 0.66]
SOURCE_PAGE_MODES = ["source", "reflowed"]


def build_unit(task: dict) -> dict:
    if task.get("layout_source", "none") != "none":
        return _build_source(task)
    return _build_auto(task)


def _build_source(task: dict) -> dict:
    best, attempts = None, []
    for scale in SOURCE_SCALES:
        too_wide = False
        for mode in SOURCE_PAGE_MODES:
            for spacing in SPACINGS:
                rec = _attempt(task, spacing, 0.6, scale, mode)
                attempts.append({"page_layout": mode, "scale": scale, "staffsep_pt": spacing or 46,
                                 "status": rec["status"], "failures": rec["failures"][:4]})
                if rec["status"] == "ok":
                    rec["attempts"] = attempts
                    return rec
                score = (0 if rec["pages"] else 1, sum(not p["ok"] for p in rec["pages"]))
                if best is None or score < best[0]:
                    best = (score, (spacing, scale, mode))
                failed = {c for p in rec["pages"] for c in p["failed_checks"]}
                if any("too wide" in f for f in rec["failures"]) or failed & {"bars_match", "layout_match"}:
                    too_wide = True
                    break  # a source system does not fit at this scale: next scale
                if not failed or not failed <= {"systems_apart"}:
                    break  # source page too full / other problem: next page mode
            if too_wide:
                break
    # fallback: some source system cannot be engraved on A4 at >= 5.5 mm staff height by abcm2ps.
    # Keep every source `$` and let abcm2ps add the breaks it needs (labels still match the image).
    rec = _build_auto(task)
    rec["attempts"] = attempts + [dict(a, page_layout="abcm2ps-split") for a in rec["attempts"]]
    rec["page_layout"] = "abcm2ps-split"
    rec["source_layout_unfit"] = True
    if rec["status"] != "ok":
        spacing, scale, mode = best[1]
        rec = _attempt(task, spacing, 0.6, scale, mode)  # report the best source-layout attempt
        rec["attempts"] = attempts
    return rec


def _build_auto(task: dict) -> dict:
    """No source layout: abcm2ps chooses the system and page breaks (VARIANTS x SPACINGS)."""
    best, attempts = None, []
    for slack, scale in VARIANTS:
        for spacing in SPACINGS:
            rec = _attempt(task, spacing, slack, scale)
            attempts.append({"slack_cm": slack, "scale": scale, "staffsep_pt": spacing or 46,
                             "status": rec["status"], "failures": rec["failures"][:4]})
            if rec["status"] == "ok":
                rec["attempts"] = attempts
                return rec
            score = (0 if rec["pages"] else 1, sum(not p["ok"] for p in rec["pages"]))
            if best is None or score < best[0]:
                best = (score, (slack, scale, spacing))
            failed = {c for p in rec["pages"] for c in p["failed_checks"]}
            if not failed or not failed <= SPACING_CHECKS:
                break  # not a spacing problem: next variant
    slack, scale, spacing = best[1]
    rec = _attempt(task, spacing, slack, scale)  # re-create the best failing attempt for inspection
    rec["attempts"] = attempts
    return rec


def _source_systems(doc) -> list[int]:
    """Bars per system from the `$` already in the source (every voice must agree)."""
    from .abc_pages import _TAIL
    per_voice = []
    for v in doc.voices:
        ends = [k + 1 for k, m in enumerate(v.measures) if "$" in _TAIL.search(m).group(0) or
                re.search(r"\$(?:\s|%[^\n]*(?:\n|$))*\Z", m)]
        per_voice.append(ends)
    if any(e != per_voice[0] for e in per_voice):
        raise PaginationError("voices disagree on `$` system breaks")
    ends = [e for e in per_voice[0] if e < doc.measure_count] + [doc.measure_count]
    out, prev = [], 0
    for e in ends:
        out.append(e - prev)
        prev = e
    return out


def _group(systems: list[int], page_end_bars: list[int]) -> list[list[int]]:
    """Group systems into pages that end after the given bars (each must be a system end)."""
    pages, cur, total = [], [], 0
    stops = set(page_end_bars)
    for n in systems:
        cur.append(n)
        total += n
        if total in stops:
            pages.append(cur)
            cur = []
    if cur:
        pages.append(cur)
    return pages


def _formats(work: Path, spacing: int | None, slack: float, scale: float) -> tuple[Path, Path]:
    extra = f"scale {scale}\n" + (f"staffsep {spacing}pt\n" if spacing else "")
    layout = LAYOUT_FORMAT_FILE.read_text().replace("rightmargin 2.4cm", f"rightmargin {1.8 + slack:.1f}cm")
    out = []
    for name, text in (("layout", layout), ("render", FORMAT_FILE.read_text())):
        p = work / f"{name}.fmt"
        p.write_text(text + extra, encoding="utf-8")
        out.append(p)
    return out[0], out[1]


def _attempt(task: dict, spacing: int | None, slack: float, scale: float, mode: str = "auto") -> dict:
    src = Path(task["src"])
    out_dir = Path(task["out_dir"])
    exe = Path(task["exe"])
    rec = {k: task[k] for k in ("pair_id", "collection", "composer", "work", "section", "source_abc")}
    rec.update({"status": "fail", "failures": [], "pages": []})
    raw = src.read_bytes()
    rec["source_sha256"] = hashlib.sha256(raw).hexdigest()
    work = scratch_dir(Path(task["tmp_root"]))
    rec.update({"staffsep_pt": spacing or 46, "scale": scale, "layout_right_slack_cm": slack,
                "layout_source": task.get("layout_source", "none"),
                "pdf_layout_check": task.get("pdf_layout_check", ""),
                "page_layout": mode if mode != "auto" else "abcm2ps"})
    try:
        layout_fmt, render_fmt = _formats(work, spacing, slack, scale)
        text = raw.decode("utf-8")
        doc = parse_abc(text)
        n = doc.measure_count
        rec["n_measures"] = n
        rec["n_voices"] = len(doc.voices)
        pre = clean_preamble(doc.preamble)

        # ---- layout
        if mode != "auto":
            systems = _source_systems(doc)
            ends0 = list(itertools.accumulate(systems))
            full, _ = build_page(doc, pre, PagePlan(1, 1, 1, n, ends0))
            if mode == "source":
                r = run_abcm2ps(exe, full, work, "full", render_fmt)
                got_all = sum(_layout(r.svgs, parse_abc(full).voices[0].measures), [])
                if got_all != systems:
                    raise PaginationError(f"source systems too wide at scale {scale}: abcm2ps {got_all[:12]} "
                                          f"vs $ {systems[:12]}")
                layout = _group(systems, [b for b in task.get("page_break_bars") or [] if b in set(ends0)])
            else:
                r = run_abcm2ps(exe, full, work, "full", layout_fmt)
                layout = _layout(r.svgs, parse_abc(full).voices[0].measures)
                if sum(layout, []) != systems:
                    raise PaginationError(f"source systems too wide at scale {scale}: abcm2ps "
                                          f"{sum(layout, [])[:12]} vs $ {systems[:12]}")
            full_msgs = list(r.messages)
            rec["layout_passes"] = 0
            rec["n_systems_source"] = len(systems)
        else:
            full, _ = build_page(doc, pre, PagePlan(1, 1, 1, n, []))
            r = run_abcm2ps(exe, full, work, "full", layout_fmt)
            full_msgs = list(r.messages)
            layout = _layout(r.svgs, doc.voices[0].measures)
            history = [layout]
            for _ in range(MAX_LAYOUT_PASSES):
                total = sum(sum(p) for p in layout)
                if total != n:
                    raise PaginationError(f"layout bars {total} != measures {n} (pages {layout})")
                if any(c == 0 for p in layout for c in p):
                    raise PaginationError(f"a measure is longer than one system (abcm2ps breaks inside it; "
                                          f"bar-level $ cannot express that): pages {layout}")
                _, ends, _ = _plan_from_layout(layout)
                full2, _ = build_page(doc, pre, PagePlan(1, 1, 1, n, ends))
                r2 = run_abcm2ps(exe, full2, work, "full2", layout_fmt)
                layout2 = _layout(r2.svgs, parse_abc(full2).voices[0].measures)
                history.append(layout2)
                if layout2 == layout:
                    full_msgs += r2.messages
                    break
                layout = layout2
            else:
                raise PaginationError(f"layout did not settle: {history[-3:]}")
            rec["layout_passes"] = len(history) - 1
        ranges, ends, systems_per_page = _plan_from_layout(layout)
        rec["n_pages"] = len(ranges)
        rec["full_render_messages"] = sorted({m["message"] for m in full_msgs})[:20]

        # ---- pages
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)
        rebuilt: dict[str, list[str]] = {v.voice_id: [] for v in doc.voices}
        undo_all = []
        for i, ((start, end), planned) in enumerate(zip(ranges, systems_per_page), start=1):
            plan = PagePlan(i, len(ranges), start, end, ends)
            page_text, undo = build_page(doc, pre, plan)
            completed, fixes = complete_page(page_text)
            pr = run_abcm2ps(exe, completed, work, f"p{i:03d}", render_fmt)
            got = page_systems(pr.svgs, list(parse_abc(completed).voices[0].measures))[0]
            got_flat = got[0] if len(got) == 1 else sum(got, [])
            qa = check_page(pr.svgs[0], planned, got_flat, len(pr.svgs), pr.messages, full_msgs)
            if mode != "auto":
                # the source `$` layout is reproduced exactly: same systems, same bars per system
                qa["hard"]["layout_match"] = got_flat == planned

            # round trip: the pre-completion page text (kept in meta.json) is joined back;
            # pdf2abc's strip_completions is only checked (it can misplace a re-inserted ')'
            # when several edits share a voice), so a mismatch there is a soft flag
            back = unpage(page_text, undo)
            try:
                stripped = unpage(strip_completions(completed, fixes), undo)
                exact = {k: [norm_measure(m) for m in v] for k, v in stripped.items()} == \
                        {k: [norm_measure(m) for m in v] for k, v in back.items()}
            except Exception:
                exact = False
            if not exact:
                qa["soft"].append("strip_inexact")
            for vid, ms in back.items():
                rebuilt[vid].extend(ms)

            stem = f"page-{i:03d}"
            (out_dir / f"{stem}.abc").write_text(completed, encoding="utf-8", newline="\n")
            svg_to_pdf(pr.svgs[0], out_dir / f"{stem}.pdf", title=f"{rec['pair_id']} {stem}")
            info = pdf_info(out_dir / f"{stem}.pdf")
            qa["hard"]["pdf_a4_one_page"] = info["pages"] == 1 and abs(info["width_mm"] - 210) < 0.5 \
                and abs(info["height_mm"] - 297) < 0.5
            qa["ok"] = all(qa["hard"].values())
            if task.get("previews"):
                pdf_preview(out_dir / f"{stem}.pdf", out_dir / f"{stem}.png")
            undo_all.append({"page": i, "undo": undo, "fixes": fixes, "raw_abc": page_text})
            rec["pages"].append({
                "page": i, "abc": f"{rec['pair_id']}/{stem}.abc", "pdf": f"{rec['pair_id']}/{stem}.pdf",
                "measure_start": start, "measure_end": end, "n_systems": len(planned),
                "bars_per_system": planned, "boundary_fixes": [f["kind"] for f in fixes],
                "ok": qa["ok"], "failed_checks": [k for k, v in qa["hard"].items() if not v],
                "flags": qa["soft"], "qa": qa["info"],
            })

        src_measures = {v.voice_id: [norm_measure(m) for m in v.measures] for v in doc.voices}
        got = {k: [norm_measure(m) for m in v] for k, v in rebuilt.items()}
        rec["round_trip"] = got == src_measures
        if not rec["round_trip"]:
            for vid in src_measures:
                a, b = src_measures[vid], got.get(vid, [])
                diff = next((k for k in range(max(len(a), len(b))) if k >= len(a) or k >= len(b) or a[k] != b[k]), None)
                if diff is not None:
                    rec["failures"].append(f"round trip differs: voice {vid} measure {diff + 1}")
                    break
        (out_dir / "meta.json").write_text(json.dumps(
            {"pair_id": rec["pair_id"], "source_abc": rec["source_abc"], "source_sha256": rec["source_sha256"],
             "pages": undo_all}, ensure_ascii=False, indent=1), encoding="utf-8")
        bad = [p for p in rec["pages"] if not p["ok"]]
        for p in bad:
            rec["failures"].append(f"page {p['page']}: {','.join(p['failed_checks'])}")
        rec["status"] = "ok" if rec["round_trip"] and not bad else "fail"
    except Exception as e:  # keep the batch auditable
        rec["failures"].append(f"{type(e).__name__}: {e}")
        rec["traceback"] = traceback.format_exc()[-1500:]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return rec


def collect(src_root: Path, prefix: str) -> list[dict]:
    files = sorted(src_root.rglob("*-full.abc"), key=lambda p: p.relative_to(src_root).as_posix())
    layout = {}
    lm = src_root / "layout_manifest.jsonl"
    if lm.is_file():
        for line in lm.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            layout[r["file"]] = r
    tasks = []
    for k, f in enumerate(files, start=1):
        rel = f.relative_to(src_root)
        parts = rel.parts
        tasks.append({"pair_id": f"{prefix}{k:05d}", "collection": parts[0],
                      "composer": parts[1] if len(parts) > 3 else "",
                      "work": "/".join(parts[2:-1]) if len(parts) > 3 else "/".join(parts[1:-1]),
                      "section": f.name.split("-")[0], "source_abc": rel.as_posix(), "src": str(f),
                      "layout_source": layout.get(rel.as_posix(), {}).get("layout_source", "none"),
                      "page_break_bars": layout.get(rel.as_posix(), {}).get("page_break_bars") or [],
                      "pdf_layout_check": (layout.get(rel.as_posix(), {}).get("pdf_layout_check") or {}).get("verdict", "")})
    return tasks


def write_qa_report(out_root: Path, recs: list[dict], render_info: dict, seconds: float) -> None:
    from collections import Counter
    recs = sorted(recs, key=lambda r: r["pair_id"])
    ok = [r for r in recs if r["status"] == "ok"]
    bad = [r for r in recs if r["status"] != "ok"]
    pages_ok = [p for r in ok for p in r["pages"]]
    L = [f"# QA report: {out_root.name}", "",
         f"Generated {time.strftime('%Y-%m-%d %H:%M')} in {seconds:.0f} s by `{render_info.get('command', '')}`  ",
         f"Renderer: {render_info['tool']}; PDF: {render_info['pdf']}; page {render_info['page_mm'][0]} x {render_info['page_mm'][1]} mm.",
         "", "## Totals", "",
         "| | accepted | rejected | total |", "|---|---|---|---|",
         f"| units (one `NN-full.abc` each) | {len(ok)} | {len(bad)} | {len(recs)} |",
         f"| pages (= pairs) | {len(pages_ok)} | {sum(len(r['pages']) for r in bad)} | {sum(len(r['pages']) for r in recs)} |",
         f"| measures | {sum(r.get('n_measures', 0) for r in ok)} | {sum(r.get('n_measures', 0) or 0 for r in bad)} | |",
         "", "Every accepted page passed all hard checks (scripts/make_pairs/qa.py): single_page, bars_match, "
         "no_new_errors, inside_page, systems_apart (>= 1 mm empty band), staff_height, pdf_a4_one_page, and - for "
         "units with a source layout - layout_match (systems and bars per system == the `$` in the gold file); every "
         "accepted unit passed the round trip (pages joined back == source, measure by measure).", "",
         "## Layout", "",
         "`layout_source`: where the system breaks come from (`mxl-new-system` = MuseScore export of the "
         "engraved source, `sibelius-xml-new-system` = TAVERN's Sibelius export, `none` = abcm2ps chooses). "
         "`page_layout`: `source` = the source's page breaks are kept, `reflowed` = systems kept but abcm2ps "
         "fills the A4 pages, `abcm2ps-split` = some source system is too wide for A4 even at 5.5 mm staff height, so abcm2ps "
         "adds breaks inside it (every source `$` is kept), `abcm2ps` = no source layout.", "",
         "| layout_source | page_layout | units ok | pages ok | units rejected |", "|---|---|---|---|---|"]
    for key, n in sorted(Counter((r.get("layout_source", "none"), r.get("page_layout", "")) for r in recs).items()):
        ok_k = [r for r in ok if (r.get("layout_source", "none"), r.get("page_layout", "")) == key]
        L.append(f"| {key[0]} | {key[1]} | {len(ok_k)} | {sum(len(r['pages']) for r in ok_k)} | "
                 f"{sum(1 for r in bad if (r.get('layout_source', 'none'), r.get('page_layout', '')) == key)} |")
    L += ["", "`pdf_layout_check` (RomanticGold, scripts/layout/pdf_check.py): does the MusicXML layout equal the "
          "raw PDF's layout (system-start measure numbers printed in the PDF)? Accepted units with a source "
          "layout: " + ", ".join(f"{k or '-'}: {v}" for k, v in sorted(Counter(r.get('pdf_layout_check', '')
                                  for r in ok if r.get('layout_source', 'none') != 'none').items())), ""]
    L += ["", "Scale used (accepted units): " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(r['scale'] for r in ok).items())), ""]
    L += ["## Accepted units", "",
          "Pages per unit: " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(r['n_pages'] for r in ok).items())), "",
          "Layout variant used (pagination right-margin slack cm, scale, staffsep pt): " +
          ", ".join(f"{k}: {v}" for k, v in Counter((r['layout_right_slack_cm'], r['scale'], r['staffsep_pt']) for r in ok).most_common()), "",
          "Staff height (mm): " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(p['qa']['staff_height_mm'] for p in pages_ok).items())), "",
          "Page fill (ink height / page height), accepted pages: " +
          ", ".join(f"{lo:.1f}-{lo + .2:.1f}: {sum(lo <= p['qa']['fill'] < lo + .2 for p in pages_ok)}" for lo in (0, .2, .4, .6, .8)), "",
          "Boundary completions on accepted pages: " +
          ", ".join(f"{k}: {v}" for k, v in Counter(f for p in pages_ok for f in p['boundary_fixes']).most_common()), "",
          "## Soft flags on accepted pages (kept; see qa.py)", ""]
    flags = Counter(f for p in pages_ok for f in p["flags"])
    for name in ("staves_bridged", "tight_systems", "strip_inexact", "overfull"):
        hits = [f"{r['pair_id']}/p{p['page']}" for r in ok for p in r["pages"] if name in p["flags"]]
        L.append(f"- **{name}**: {flags.get(name, 0)} pages" + (f" - {', '.join(hits)}" if hits else ""))
    L += ["", "## Rejected units (moved to `_rejected/`, status `fail` in the manifest)", "",
          "| pair_id | source | reason |", "|---|---|---|"]
    for r in bad:
        reason = "; ".join(r["failures"][:3]).replace("|", "/")
        L.append(f"| {r['pair_id']} | {r['source_abc']} | {reason[:300]} |")
    (out_root / "qa_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def write_manifests(out_root: Path, recs: list[dict], render_info: dict) -> None:
    recs = sorted(recs, key=lambda r: r["pair_id"])
    with (out_root / "manifest.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            r = {k: v for k, v in r.items() if k != "traceback"}
            r["render"] = render_info
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    cols = ["pair_id", "page", "n_pages", "collection", "composer", "work", "section", "source_abc",
            "measure_start", "measure_end", "n_systems", "layout_source", "page_layout", "pdf_layout_check", "unit_status", "page_ok", "failed_checks", "flags",
            "abc", "pdf"]
    with (out_root / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in recs:
            for p in r["pages"]:
                w.writerow([r["pair_id"], p["page"], r.get("n_pages"), r["collection"], r["composer"], r["work"],
                            r["section"], r["source_abc"], p["measure_start"], p["measure_end"], p["n_systems"],
                            r.get("layout_source"), r.get("page_layout"), r.get("pdf_layout_check"),
                            r["status"], p["ok"], ";".join(p["failed_checks"]), ";".join(p["flags"]), p["abc"], p["pdf"]])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--prefix", default="R")
    ap.add_argument("--only", action="append", help="substring filter on source path (repeatable)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--previews", action="store_true", help="also write page-NNN.png (110 dpi) next to the PDFs")
    ap.add_argument("--no-manifest", action="store_true", help="pilot runs: do not rewrite manifest files")
    a = ap.parse_args(argv)
    a.src, a.out = a.src.resolve(), a.out.resolve()

    exe = find_abcm2ps()
    tasks = collect(a.src, a.prefix)
    if a.only:
        tasks = [t for t in tasks if any(s in t["source_abc"] for s in a.only)]
    if a.limit:
        tasks = tasks[: a.limit]
    a.out.mkdir(parents=True, exist_ok=True)
    tmp_root = a.out / "_work"
    tmp_root.mkdir(exist_ok=True)
    for t in tasks:
        t.update({"out_dir": str(a.out / t["pair_id"]), "exe": str(exe), "tmp_root": str(tmp_root),
                  "previews": a.previews})
    render_info = {"tool": abcm2ps_version(exe), "format": (Path(__file__).parent / "render.fmt").read_text(),
                   "page_mm": [210, 297], "pdf": "abcm2ps SVG -> PyMuPDF vector PDF"}
    t0 = time.time()
    recs = []
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        futs = [pool.submit(build_unit, t) for t in tasks]
        for k, f in enumerate(as_completed(futs), start=1):
            r = f.result()
            recs.append(r)
            if r["status"] != "ok":
                print(f"[{k}/{len(tasks)}] FAIL {r['pair_id']} {r['source_abc']}: {r['failures'][:3]}", flush=True)
            if k % 50 == 0 or k == len(tasks):
                print(f"[{k}/{len(tasks)}] ok={sum(x['status'] == 'ok' for x in recs)} {time.time() - t0:.0f}s", flush=True)
    shutil.rmtree(tmp_root, ignore_errors=True)
    if not a.no_manifest:
        rejected = a.out / "_rejected"
        if rejected.exists():
            shutil.rmtree(rejected)
        for r in recs:
            if r["status"] != "ok" and (a.out / r["pair_id"]).exists():
                rejected.mkdir(exist_ok=True)
                shutil.move(str(a.out / r["pair_id"]), str(rejected / r["pair_id"]))
                for p in r["pages"]:
                    p["abc"], p["pdf"] = f"_rejected/{p['abc']}", f"_rejected/{p['pdf']}"
        render_info["command"] = "python -m make_pairs.build " + " ".join(sys.argv[1:] if argv is None else argv)
        write_manifests(a.out, recs, render_info)
        write_qa_report(a.out, recs, render_info, time.time() - t0)
    else:
        (a.out / "pilot_manifest.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(recs, key=lambda r: r["pair_id"])),
            encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
