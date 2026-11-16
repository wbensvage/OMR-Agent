"""Put ``$`` at the REAL system breaks of a gold ``NN-full.abc``, taken from the engraved source.

Source of the layout: the section's MusicXML slice (RomanticGold: ``processed/.../NN-full.musicxml``,
cut from the MuseScore export that also produced ``raw/*.pdf``) carries ``<print new-system="yes">`` /
``<print new-page="yes">`` on the first measure of every system / page.  Those measures are mapped onto
the ABC bars and ``$`` is written after the last bar of each system, in every voice.

The mapping is never assumed; it is checked bar by bar:
  * ABC -> MusicXML with abctoolkit's abc2xml (fapvar T4 path); per-bar signature = multiset of
    (step, octave) of the non-grace pitched notes over all staves; the same from the source slice;
  * bar counts equal -> identity map, else difflib alignment of the signature sequences;
  * every break j (source measure j starts a system) must map to ABC bar k with both sides of the
    break (j-1 <-> k-1 and j <-> k) similar (>= MIN_SIM) -- otherwise the file is left unchanged.
Invariant of the write: removing every body ``$`` from the new text gives exactly the old text with
its body ``$`` removed (so nothing but line-break placement changes); the NotaGen gate must still pass.

Run with the fapvar conda env (it has abctoolkit 0.0.6 + the vendored copy fapvar's gate imports):
    conda run -n fapvar python -m layout.source_breaks \
        --gold ../data/Romantic/full_abc --fapvar <...>/Audio2PianoScore/fapvar [--write]
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import difflib
import hashlib
import importlib.util
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from make_pairs.abc_pages import parse_abc  # noqa: E402

MIN_SIM = 0.75


# ----------------------------------------------------------------------------- MusicXML side

def read_xml(path: Path) -> ET.Element:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, count=1)
    text = re.sub(r"^<\?xml[^>]*\?>", "", text.lstrip("\ufeff").lstrip())
    return ET.fromstring(text)


def xml_measures(root: ET.Element) -> list[dict]:
    """Per measure index: number, system/page start flags, pitch signature (all parts)."""
    parts = root.findall("part")
    if not parts:
        raise ValueError("no <part> (timewise MusicXML?)")
    n = len(parts[0].findall("measure"))
    out = [{"number": None, "system": False, "page": False, "sig": collections.Counter()} for _ in range(n)]
    for part in parts:
        for i, meas in enumerate(part.findall("measure")):
            if i >= n:
                break
            rec = out[i]
            if rec["number"] is None:
                rec["number"] = meas.get("number")
            for pr in meas.findall("print"):
                if pr.get("new-system") == "yes":
                    rec["system"] = True
                if pr.get("new-page") == "yes":
                    rec["page"] = True
                    rec["system"] = True
            for note in meas.findall("note"):
                if note.find("grace") is not None:
                    continue
                p = note.find("pitch")
                if p is not None:
                    rec["sig"][(p.findtext("step"), p.findtext("octave"))] += 1
    return out


# ----------------------------------------------------------------------------- ABC side

_X2 = None


def abc2xml_module(fapvar: Path):
    global _X2
    if _X2 is None:
        sys.path.insert(0, str(fapvar.parent / "abctoolkit-0.0.6" / "src"))
        from abctoolkit import abc2xml as X  # noqa: E402
        _X2 = X
    return _X2


def abc_signatures(text: str, fapvar: Path) -> list[collections.Counter]:
    X = abc2xml_module(fapvar)
    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(err):
        xml = X.fixDoctype(X.mxm.parse(text, False, False, False))
    root = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    return [m["sig"] for m in xml_measures(root)]


def _sim_exact(a: collections.Counter, b: collections.Counter) -> float:
    na, nb = sum(a.values()), sum(b.values())
    if na == 0 and nb == 0:
        return 1.0
    return sum((a & b).values()) / max(na, nb)


def _pc(c: collections.Counter) -> collections.Counter:
    out = collections.Counter()
    for (step, _octave), k in c.items():
        out[step] += k
    return out


def sim(a: collections.Counter, b: collections.Counter) -> float:
    """Bar similarity in [0, 1]; octave-blind matches (8va written vs sounding) count 0.95."""
    return max(_sim_exact(a, b), 0.95 * _sim_exact(_pc(a), _pc(b)))


GAP = -0.4
SHIFT = 0.3


def align(abc_sigs: list, xml_sigs: list) -> dict[int, int]:
    """xml index -> abc index: global alignment maximising sum(sim - SHIFT), gaps cost GAP."""
    n, m = len(xml_sigs), len(abc_sigs)
    S = [[sim(xml_sigs[i], abc_sigs[j]) for j in range(m)] for i in range(n)]
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        D[i][0], P[i][0] = i * GAP, 1
    for j in range(1, m + 1):
        D[0][j], P[0][j] = j * GAP, 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            opts = (D[i - 1][j - 1] + S[i - 1][j - 1] - SHIFT, D[i - 1][j] + GAP, D[i][j - 1] + GAP)
            k = max(range(3), key=lambda t: opts[t])
            D[i][j], P[i][j] = opts[k], k
    out, i, j = {}, n, m
    while i > 0 or j > 0:
        k = P[i][j] if i > 0 and j > 0 else (1 if i > 0 else 2)
        if k == 0:
            out[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif k == 1:
            i -= 1
        else:
            j -= 1
    return out


# ----------------------------------------------------------------------------- $ handling

def body_dollars_removed(text: str) -> str:
    """Text with every ``$`` outside header lines, quotes, decorations and comments removed."""
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if re.match(r"^[A-Za-z]:", line) or line.startswith("%"):
            out.append(line)
            continue
        buf, q, dec, com = [], False, None, False
        for ch in line:
            if com:
                buf.append(ch)
                continue
            if q:
                buf.append(ch)
                q = ch != '"'
                continue
            if dec:
                buf.append(ch)
                if ch == dec:
                    dec = None
                continue
            if ch == '"':
                q = True
            elif ch == "!":
                dec = "!"
            elif ch == "%":
                com = True
            elif ch == "$":
                continue
            buf.append(ch)
        out.append("".join(buf))
    return "\n".join(out)


_TAIL = re.compile(r"((?:\s|%[^\n]*(?:\n|$))*)\Z")


def set_breaks(text: str, system_ends: set[int]) -> str:
    """Return ``text`` with body ``$`` exactly after the bars in ``system_ends`` (1-based)."""
    clean = body_dollars_removed(text)
    doc = parse_abc(clean)
    n = doc.measure_count
    out = [doc.preamble]
    for v in doc.voices:
        ms = list(v.measures)
        rest = v.body[len("".join(ms)):]
        for k in range(len(ms)):
            if (k + 1) in system_ends and (k + 1) < n:
                tail = _TAIL.search(ms[k])
                ms[k] = ms[k][: tail.start()] + "$" + ms[k][tail.start():]
        out.append(v.selector + "\n" + "".join(ms) + rest)
    new = "".join(out)
    if body_dollars_removed(new) != clean:
        raise AssertionError("rebuild is not exact")
    return new


_ENDS_WITH_BREAK = re.compile(r"\$(?:\s|%[^\n]*(?:\n|$))*\Z")


def system_ends_of(text: str) -> list[int]:
    v = parse_abc(text).voices[0]
    return [k + 1 for k, m in enumerate(v.measures) if _ENDS_WITH_BREAK.search(m)]


# ----------------------------------------------------------------------------- per file

def align_in(xs_sigs: list, raw_sigs: list) -> tuple[dict[int, int], float]:
    """Semi-global alignment: every slice measure is aligned, raw has free leading / trailing gaps.
    Returns (slice index -> raw index, score)."""
    n, m = len(xs_sigs), len(raw_sigs)
    NEG = float("-inf")
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        D[i][0], P[i][0] = i * GAP, 1
    for i in range(1, n + 1):
        xi = xs_sigs[i - 1]
        for j in range(1, m + 1):
            opts = (D[i - 1][j - 1] + sim(xi, raw_sigs[j - 1]) - SHIFT, D[i - 1][j] + GAP, D[i][j - 1] + GAP)
            k = max(range(3), key=lambda t: opts[t])
            D[i][j], P[i][j] = opts[k], k
    jbest = max(range(m + 1), key=lambda j: D[n][j])
    out, i, j = {}, n, jbest
    while i > 0:
        k = P[i][j] if j > 0 else 1
        if k == 0:
            out[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif k == 1:
            i -= 1
        else:
            j -= 1
    del NEG
    return out, D[n][jbest]


def transfer_layout(xs: list[dict], raw_xml: Path) -> dict:
    """Copy system / page flags from the whole-work source onto the slice measures (in place).

    The slice is aligned into the whole work; accepted only if >= 90 % of its measures match a raw
    measure with sim >= MIN_SIM, and every raw system start inside the matched window lands on a
    matched slice measure (no break is lost)."""
    raw = xml_measures(read_xml(raw_xml))
    m, _ = align_in([x["sig"] for x in xs], [r["sig"] for r in raw])
    good = [i for i, r in m.items() if sim(xs[i]["sig"], raw[r]["sig"]) >= MIN_SIM]
    info = {"raw_measures": len(raw), "slice_measures": len(xs), "matched": len(good)}
    if not m or len(good) < 0.9 * len(xs):
        info["raw_window_sim"] = round(len(good) / max(1, len(xs)), 3)
        return info
    lo, hi = min(m.values()), max(m.values())
    info["raw_window"] = [raw[lo]["number"], raw[hi]["number"]]
    inv = {r: i for i, r in m.items()}
    lost = [raw[r]["number"] for r in range(lo + 1, hi + 1) if raw[r]["system"] and r not in inv]
    if lost:
        info["raw_window_sim"] = round(len(good) / len(xs), 3)
        info["lost_breaks"] = lost[:6]
        return info
    for i, x in enumerate(xs):
        r = m.get(i)
        x["system"] = bool(r is not None and raw[r]["system"])
        x["page"] = bool(r is not None and raw[r]["page"])
        if r is not None:
            x["number"] = raw[r]["number"]
    info["raw_window_sim"] = round(len(good) / len(xs), 3)
    info["transferred"] = True
    return info


def map_file(abc_path: Path, xml_path: Path, fapvar: Path, raw_xml: Path | None = None) -> dict:
    text = abc_path.read_text(encoding="utf-8")
    rec = {"file": None, "layout_source": "none", "sha256_before": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    xs = xml_measures(read_xml(xml_path))
    if raw_xml is not None:
        info = transfer_layout(xs, raw_xml)
        rec["raw_layout"] = info | {"file": raw_xml.name}
        if not info.get("transferred"):
            rec["reason"] = f"slice not located in raw layout file (best window sim {info['raw_window_sim']})"
            return rec
    doc = parse_abc(text)
    n = doc.measure_count
    asigs = abc_signatures(text, fapvar)
    rec.update({"n_abc_bars": n, "n_abc2xml_measures": len(asigs), "n_src_measures": len(xs),
                "src_measure_numbers": [xs[0]["number"], xs[-1]["number"]] if xs else None})
    if len(asigs) != n:
        rec["reason"] = f"abc2xml measures {len(asigs)} != ABC bars {n}"
        return rec
    m = align(asigs, [x["sig"] for x in xs])
    sims = [sim(xs[j]["sig"], asigs[k]) for j, k in m.items()]
    rec["mapped_measures"] = len(m)
    rec["exact_share"] = round(sum(s == 1.0 for s in sims) / max(1, len(xs)), 3)
    starts = [j for j, x in enumerate(xs) if x["system"] and j > 0]
    pages = [j for j, x in enumerate(xs) if x["page"] and j > 0]
    ends, bad = [], []
    inv = {k: j for j, k in m.items()}
    for j in starts:
        k = m.get(j)
        if k is None or k == 0 or (k - 1) not in inv or inv[k - 1] >= j:
            # source bar unmatched (deleted / added in the gold), or the break falls before ABC bar 1
            if k == 0:
                continue
            bad.append({"src_measure": xs[j]["number"], "sim": None})
            continue
        s0, s1 = sim(xs[inv[k - 1]]["sig"], asigs[k - 1]), sim(xs[j]["sig"], asigs[k])
        if min(s0, s1) >= MIN_SIM:
            ends.append(k)          # ABC bar k (1-based) ends a system
        else:
            bad.append({"src_measure": xs[j]["number"], "sim": [round(s0, 2), round(s1, 2)]})
    rec["n_systems"] = len(ends) + 1
    rec["src_breaks"] = len(starts)
    rec["page_break_bars"] = sorted({m[j] for j in pages if m.get(j)})   # ABC bar (1-based) ending a page
    if not starts:
        rec["reason"] = "source slice has no system breaks"
        return rec
    if bad:
        rec["reason"] = f"{len(bad)}/{len(starts)} breaks not verified: {bad[:4]}"
        return rec
    new = set_breaks(text, set(ends))
    if body_dollars_removed(new) != body_dollars_removed(text):
        rec["reason"] = "internal: $ rewrite changed non-$ content"
        return rec
    got = system_ends_of(new)
    if got != sorted(ends):
        rec["reason"] = f"internal: written breaks {got[:8]} != planned {sorted(ends)[:8]}"
        return rec
    rec.update({"layout_source": "sibelius-xml-new-system" if raw_xml is not None else "mxl-new-system",
                "system_end_bars": sorted(ends),
                "confidence": round(min(1.0, sum(sims) / max(1, len(sims))), 3), "_new": new})
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", type=Path, required=True, help="data/Romantic/full_abc")
    ap.add_argument("--fapvar", type=Path, required=True, help="Audio2PianoScore/fapvar (read-only)")
    ap.add_argument("--collections", nargs="*", default=["RomanticGold"])
    ap.add_argument("--only", action="append")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--manifest", type=Path)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    gate = None
    spec = importlib.util.spec_from_file_location("notagen_gate", a.fapvar / "scripts" / "notagen_gate.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)

    # TAVERN: the slices lost <print>; the whole-work Sibelius export (tavern_index.csv) keeps it
    tavern_raw = {}
    idx = a.fapvar / "data" / "TAVERN" / "manifests" / "tavern_index.csv"
    if idx.is_file():
        import csv
        for row in csv.DictReader(idx.open(encoding="utf-8-sig")):
            if row.get("full_score_xml"):
                tavern_raw[row["opus_dir_name"].replace("\\", "/")] = \
                    a.fapvar / "data" / "TAVERN" / "raw" / row["full_score_xml"].replace("\\", "/")

    recs = []
    for coll in a.collections:
        for f in sorted((a.gold / coll).rglob("*-full.abc")):
            rel = f.relative_to(a.gold).as_posix()
            if a.only and not any(s in rel for s in a.only):
                continue
            src_xml = a.fapvar / "data" / coll / "processed" / f.relative_to(a.gold / coll).with_suffix(".musicxml")
            if not src_xml.is_file():
                recs.append({"file": rel, "layout_source": "none", "reason": "no source MusicXML slice"})
                continue
            raw_xml = None
            if coll == "TAVERN":
                raw_xml = tavern_raw.get(f.relative_to(a.gold / coll).parent.as_posix())
                if raw_xml is None or not raw_xml.is_file():
                    recs.append({"file": rel, "layout_source": "none", "reason": "no whole-work layout XML"})
                    print(f"{rel}: none (no whole-work layout XML)")
                    continue
            try:
                rec = map_file(f, src_xml, a.fapvar, raw_xml)
            except Exception as e:  # keep auditable
                rec = {"layout_source": "none", "reason": f"{type(e).__name__}: {e}"[:300]}
            rec["file"] = rel
            rec["source_layout_file"] = src_xml.relative_to(a.fapvar).as_posix()
            new = rec.pop("_new", None)
            if new is not None:
                tmp = f.with_suffix(".tmp_layout")
                tmp.write_text(new, encoding="utf-8", newline="\n")
                verdict, _ = gate.run(str(tmp), min_bars=0)
                tmp.unlink()
                if verdict != "ok":
                    rec.update({"layout_source": "none", "reason": f"gate after $ rewrite: {verdict}"})
                else:
                    rec["sha256_after"] = hashlib.sha256(new.encode("utf-8")).hexdigest()
                    if a.write:
                        tmp = f.with_suffix(".tmp_layout")
                        tmp.write_text(new, encoding="utf-8", newline="\n")
                        tmp.replace(f)
            if rec.get("layout_source") == "none":
                rec.setdefault("sha256_after", rec.get("sha256_before"))
            recs.append(rec)
            print(f"{rel}: {rec['layout_source']} systems={rec.get('n_systems')} "
                  f"exact={rec.get('exact_share')} {rec.get('reason', '')}", flush=True)
    for r in recs:  # files skipped early were not touched: record their hash too
        if "sha256_after" not in r:
            h = hashlib.sha256((a.gold / r["file"]).read_bytes()).hexdigest()
            r.setdefault("sha256_before", h)
            r["sha256_after"] = h
    c = collections.Counter(r["layout_source"] for r in recs)
    print("summary:", dict(c))
    if a.manifest:
        with a.manifest.open("w", encoding="utf-8", newline="\n") as fh:
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
