"""Observable state carry on real page boundaries, controlled missing-header errors.

Previous pages are correct in this experiment. This does not establish recovery of
wrong explicit fields, voice remapping, missing ties/slurs, or accumulated OMR errors.
"""
from __future__ import annotations

import collections
import json
import re

from omr_agent.abc import text as T
from omr_agent.data.pairs import load_pages, work_split
from omr_agent.env.state import ScoreState, _CLEF, key_clef
from omr_agent.eval.metrics import bootstrap_ci
from omr_agent.utils.runs import new_run, write_json


def signature(abc):
    d = T.split(abc)
    key, _ = key_clef(d.header_field("K") or "")
    return {"K": key, "M": d.header_field("M"), "L": d.header_field("L"),
            "clefs": {v: (_CLEF.search(line).group(1) if _CLEF.search(line) else None)
                      for v, line in d.voice_decls().items()}}


def omit(abc, fields):
    d = T.split(abc)
    for tag in ("K", "M", "L"):
        if tag in fields:
            d.set_header_field(tag, None)
    if "clefs" in fields:
        d.header = [_CLEF.sub("", line).rstrip() if line.startswith("V:") else line for line in d.header]
    return T.serialize(d)


def run(cfg):
    dest = new_run(cfg["name"], cfg)
    units = collections.defaultdict(list)
    for p in load_pages():
        if work_split(p.work_key) in cfg["splits"] and p.work_key not in cfg.get("exclude_works", []):
            units[p.pair_id].append(p)
    rows = []
    for unit, pages in sorted(units.items()):
        state = ScoreState()
        for page in sorted(pages, key=lambda p: p.page):
            abc = page.abc_path.read_text(encoding="utf-8")
            if state.pages_seen:
                for kind, fields in [("clean", []), ("K", ["K"]), ("M", ["M"]),
                                     ("L", ["L"]), ("clefs", ["clefs"]),
                                     ("mixed", ["K", "M", "L", "clefs"])]:
                    candidate = omit(abc, fields) if fields else abc
                    repaired, log = state.restore_missing(candidate)
                    a, b = T.split(abc), T.split(repaired)
                    rows.append({"page": f"{unit}/{page.page}", "work": page.work_key,
                                 "split": work_split(page.work_key), "kind": kind,
                                 "success": signature(repaired) == signature(abc),
                                 "body_unchanged": all(a.body(v) == b.body(v) for v in a.voices),
                                 "changed": repaired != candidate, "log": log,
                                 "expected": signature(abc), "actual": signature(repaired),
                                 "candidate": candidate, "repaired": repaired})
            state.observe(abc)
    (dest / "rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    metrics = {"scope": "omitted K/M/L/clef only, correct previous pages; not full H5"}
    for split in cfg["splits"]:
        sr = [r for r in rows if r["split"] == split]
        summary = {}
        for kind in sorted({r["kind"] for r in sr}):
            rs = [r for r in sr if r["kind"] == kind]
            groups = collections.defaultdict(list)
            for r in rs:
                groups[r["work"]].append(r)
            def rate(gs):
                flat = [r for g in gs for r in g]
                return sum(r["success"] for r in flat)/len(flat)
            summary[kind] = {"n": len(rs), "n_works": len(groups),
                             "recovery": rate(list(groups.values())),
                             "ci95": bootstrap_ci(groups.values(), rate, n=500),
                             "body_changes": sum(not r["body_unchanged"] for r in rs),
                             "changed": sum(r["changed"] for r in rs)}
        metrics[split] = summary
    write_json(dest / "metrics.json", metrics)
    return dest
