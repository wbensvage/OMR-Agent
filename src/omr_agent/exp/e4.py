"""E4: targeted operator recovery and collateral damage on uncorrupted pages.

Independent evaluator compares to original reference; operators never see it.
"""
from __future__ import annotations

import collections
import hashlib
import json
import random
import re
from multiprocessing import Pool

from omr_agent.abc import text as T, tools, musicxml
from omr_agent.data.pairs import load_pages, work_split
from omr_agent.eval.metrics import note_error
from omr_agent.rules.registry import repair, violations
from omr_agent.utils.runs import new_run, write_json


def injections(abc: str):
    # Inverse transformations apply only to existing valid surface forms.
    patterns = [("S21", r"-\)", ")-"),
                ("S22", r"\)(![^!\s]*\)!)", r"\1)"),
                ("S24", r"-(![^!\s]*\)!)", r"\1-")]
    doc = T.split(abc)
    # R21 is always applicable before a real note, outside annotations.
    for v in doc.voices:
        notes = [t for t in T.tokens(doc.body(v)) if t.kind == "note"]
        if notes:
            d = T.split(abc)
            b = d.body(v); p = notes[0].start
            d.set_body(v, b[:p] + "!courtesy!" + b[p:])
            yield "R21", T.serialize(d)
            break
    for rid, pat, replacement in patterns:
        for v in doc.voices:
            b = doc.body(v)
            masks = T.masked_ranges(b)
            matches = [m for m in re.finditer(pat, b)
                       if not any(a <= m.start() < z for a, z in masks)]
            if matches:
                m = matches[0]
                d = T.split(abc)
                d.set_body(v, b[:m.start()] + m.expand(replacement) + b[m.end():])
                yield rid, T.serialize(d)
                break


def _job(page):
    abc = page.abc_path.read_text(encoding="utf-8")
    rows = []
    gold = tools.abc2xml(abc)
    if not gold.ok:
        return [{"page": f"{page.pair_id}/{page.page}", "skip": "unreadable_reference"}]
    gv = musicxml.parse(gold.output)
    for kind, candidate in [("clean", abc), *injections(abc)]:
        fixed, log = repair(candidate)
        rr = tools.abc2xml(fixed)
        err = note_error(musicxml.parse(rr.output) if rr.ok else None, gv)
        # Damage also includes literal edits on already conforming references. For clean
        # pages with known violations, event/direction checks still cannot certify all marks.
        before, after = violations(candidate), violations(fixed)
        rows.append({"page": f"{page.pair_id}/{page.page}", "work": page.work_key,
                     "split": work_split(page.work_key), "kind": kind,
                     "before": before, "after": after, "event_error_after": err,
                     "exact_recovery": fixed == abc, "changed": fixed != candidate,
                     "idempotent": repair(fixed)[0] == fixed, "log": log,
                     "candidate": candidate, "repaired": fixed,
                     "reference_sha256": hashlib.sha256(abc.encode()).hexdigest()})
    return rows


def run(cfg):
    dest = new_run(cfg["name"], cfg)
    works = collections.defaultdict(list)
    for p in load_pages():
        if work_split(p.work_key) in cfg["splits"] and p.work_key not in cfg.get("exclude_works", []):
            works[p.work_key].append(p)
    rng = random.Random(cfg["seed"])
    selected = []
    for w, ps in sorted(works.items()):
        rng.shuffle(ps)
        selected.extend(ps[:cfg["max_pages_per_work"]])
    rows = []
    with Pool(cfg["workers"]) as pool:
        for result in pool.imap_unordered(_job, selected):
            rows.extend(result)
    (dest / "rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    metrics = {"skipped": [r for r in rows if "skip" in r]}
    for split in cfg["splits"]:
        rs = [r for r in rows if r.get("split") == split]
        summary = {}
        for kind in sorted({r["kind"] for r in rs}):
            group = [r for r in rs if r["kind"] == kind]
            summary[kind] = {"n": len(group), "n_works": len({r["work"] for r in group}),
                             "exact_recovery": sum(r["exact_recovery"] for r in group)/len(group),
                             "event_damage_rate": sum(r["event_error_after"] > 0 for r in group)/len(group),
                             "changed_rate": sum(r["changed"] for r in group)/len(group),
                             "violations_before": sum(sum(r["before"].values()) for r in group),
                             "violations_after": sum(sum(r["after"].values()) for r in group),
                             "idempotence_failures": sum(not r["idempotent"] for r in group)}
        metrics[split] = summary
    write_json(dest / "metrics.json", metrics)
    return dest
