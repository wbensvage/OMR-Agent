"""Summarise raw Phase 1 rows without rerunning or changing inference.

Usage: python scripts/audit_phase1.py <E4 run> <E5 run>
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

from omr_agent.eval.metrics import bootstrap_ci
from omr_agent.utils.runs import write_json


def main(folder):
    folder = Path(folder)
    rows = [json.loads(s) for s in (folder / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
    out = {}
    for split in ("dev", "val"):
        for kind in sorted({r["kind"] for r in rows if r.get("split") == split}):
            rs = [r for r in rows if r.get("split") == split and r["kind"] == kind]
            groups = collections.defaultdict(list)
            for r in rs:
                groups[r["work"]].append(r)
            flag = "exact_recovery" if "exact_recovery" in rs[0] else "success"
            def rate(gs):
                flat = [r for g in gs for r in g]
                return sum(r[flag] for r in flat)/len(flat)
            out[f"{split}/{kind}"] = {"n": len(rs), "works": len(groups),
                                      "recovery": rate(list(groups.values())),
                                      "work_bootstrap_ci95": bootstrap_ci(groups.values(), rate, n=500)}
            if kind == "clean":
                # Zero empirical failures produce a degenerate bootstrap. Give an explicit
                # one-sided binomial bound at the work level instead of claiming certainty.
                failures = sum(any(not r[flag] for r in g) for g in groups.values())
                out[f"{split}/{kind}"]["works_with_damage"] = failures
                if failures == 0:
                    out[f"{split}/{kind}"]["zero_failure_work_risk_upper95"] = 1-.05**(1/len(groups))
    write_json(folder / "audit.json", out)
    print(folder / "audit.json")


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        main(folder)
