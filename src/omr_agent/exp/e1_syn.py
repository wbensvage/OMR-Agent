"""E1-syn — does the reference-free symbolic judge track true error? (H1, synthetic errors)

For every sampled gold page: the clean page + corrupted variants (single-op variants for per-op detection,
mixed variants at several severities for correlation / ranking). Per variant we record the judge score and
checks (no reference used) and the true note error vs gold (reference used only for evaluation).

Metrics (reported per split, with work-level cluster-bootstrap 95% CI):
  spearman        rho(judge score, true error) over all variants
  auroc_abs       AUROC of judge score for "true error > 0"
  pair_rank_acc   within a page, P(judge orders two variants like their true errors) — what best-of-N needs
  detect[op]      P(score(variant) > score(clean)) for single-edit variants, per op / family
  false_alarm     share of clean gold pages with score > 0
"""
from __future__ import annotations

import collections
import itertools
import json
import random
import hashlib
from multiprocessing import Pool
from pathlib import Path

from omr_agent.abc import musicxml, tools
from omr_agent.data.pairs import load_pages, work_split
from omr_agent.eval.metrics import auroc, bootstrap_ci, note_error, spearman
from omr_agent.judge.symbolic import SymbolicJudge
from omr_agent.models.corrupt import FAMILY_OF, OPS, corrupt
from omr_agent.utils.runs import new_run, write_json

_CFG: dict = {}


def _init(cfg):
    global _CFG
    _CFG = cfg


def _page_job(args):
    idx, page_dict = args
    cfg = _CFG
    rng = random.Random(cfg["seed"] * 100003 + idx)
    judge = SymbolicJudge(**cfg.get("judge", {}))
    gold = Path(page_dict["abc_path"]).read_text(encoding="utf-8")
    g = tools.abc2xml(gold, "v238")
    if not g.ok:
        return [{"page": page_dict["id"], "skip": "gold_unreadable"}]
    gview = musicxml.parse(g.output)
    variants = [("clean", 0, gold, [])]
    for op in OPS:
        for k in range(cfg["single_per_op"]):
            t, e = corrupt(gold, 1, rng, ops=[op])
            if e:
                variants.append(("single", 1, t, e))
    for m in cfg["severities"]:
        for k in range(cfg["mixed_per_severity"]):
            t, e = corrupt(gold, m, rng)
            if e:
                variants.append(("mixed", m, t, e))
    rows = []
    for vi, (kind, m, t, e) in enumerate(variants):
        rep = judge.judge(t)
        err = note_error(rep.artifacts["view"], gview)
        rows.append({"page": page_dict["id"], "work": page_dict["work"], "split": page_dict["split"], "vi": vi,
                     "kind": kind, "m": m, "ops": [x.op for x in e], "err": err, "score": rep.score,
                     "checks": rep.checks, "edits": [vars(x) for x in e],
                     "abc_sha256": hashlib.sha256(t.encode()).hexdigest(),
                     "gold_sha256": hashlib.sha256(gold.encode()).hexdigest(),
                     "abc": t, "details": rep.details})
    return rows


def _analyse(rows: list[dict]) -> dict:
    by_work = collections.defaultdict(list)
    for r in rows:
        by_work[r["work"]].append(r)

    def flat(groups):
        return [r for g in groups for r in g]

    def s_spear(groups):
        rs = flat(groups)
        return spearman([r["score"] for r in rs], [r["err"] for r in rs])

    def s_auc(groups):
        rs = flat(groups)
        return auroc([r["score"] for r in rs], [int(r["err"] > 0) for r in rs])

    def s_pair(groups):
        ok = tot = 0
        pages = collections.defaultdict(list)
        for gi, group in enumerate(groups):
            for r in group:
                pages[(gi, r["page"])].append(r)
        for vs in pages.values():
            for a, b in itertools.combinations(vs, 2):
                if a["err"] == b["err"]:
                    continue
                tot += 1
                if a["score"] == b["score"]:
                    ok += 0.5
                elif (a["score"] < b["score"]) == (a["err"] < b["err"]):
                    ok += 1
        return ok / tot if tot else float("nan")

    groups = list(by_work.values())
    out = {"n_rows": len(rows), "n_pages": len({r["page"] for r in rows}), "n_works": len(groups)}
    for name, f in (("spearman", s_spear), ("auroc_abs", s_auc), ("pair_rank_acc", s_pair)):
        out[name] = {"value": f(groups), "ci95": bootstrap_ci(groups, f, n=500)}
    clean = {r["page"]: r for r in rows if r["kind"] == "clean"}
    out["false_alarm"] = sum(1 for r in clean.values() if r["score"] > 0) / max(1, len(clean))
    det = collections.defaultdict(list)
    for r in rows:
        if r["kind"] == "single" and r["page"] in clean and r["err"] > 0:
            hit = r["score"] > clean[r["page"]]["score"]
            det[r["ops"][0]].append(hit)
            det["family:" + FAMILY_OF[r["ops"][0]]].append(hit)
    out["detect"] = {k: {"rate": sum(v) / len(v), "n": len(v)} for k, v in sorted(det.items())}
    out["ineffective_single_edits"] = sum(r["kind"] == "single" and r["err"] == 0 for r in rows)
    # per-check AUROC (which checks carry signal)
    chk = sorted({k for r in rows for k in r["checks"]})
    out["auroc_per_check"] = {k: auroc([r["checks"][k] for r in rows], [int(r["err"] > 0) for r in rows]) for k in chk}
    return out


def run(cfg: dict) -> Path:
    run_dir = new_run(cfg["name"], cfg)
    pages = load_pages()
    rng = random.Random(cfg["seed"])
    chosen = []
    for split in cfg["splits"]:
        per_work = collections.defaultdict(list)
        for p in pages:
            if work_split(p.work_key) == split and p.work_key not in cfg.get("exclude_works", []):
                per_work[p.work_key].append(p)
        for wk, ps in sorted(per_work.items()):
            rng.shuffle(ps)
            for p in ps[: cfg["max_pages_per_work"]]:
                chosen.append({"id": f"{p.pair_id}/p{p.page:03d}", "work": wk, "split": split,
                               "abc_path": str(p.abc_path)})
    if not chosen:
        raise ValueError("No eligible pages selected")
    write_json(run_dir / "selection.json", chosen)
    jobs = list(enumerate(chosen))
    rows = []
    with Pool(cfg.get("workers", 8), initializer=_init, initargs=(cfg,)) as pool:
        for rs in pool.imap_unordered(_page_job, jobs):
            rows.extend(rs)
    skipped = [r for r in rows if "skip" in r]
    rows = [r for r in rows if "skip" not in r]
    with open(run_dir / "rows.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    metrics = {"skipped": skipped}
    for split in cfg["splits"]:
        metrics[split] = _analyse([r for r in rows if r["split"] == split])
    write_json(run_dir / "metrics.json", metrics)
    return run_dir
