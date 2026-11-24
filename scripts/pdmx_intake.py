"""PDMX inventory, evidence-based instrument check and bounded ABC pilot.

Run: python scripts/pdmx_intake.py inventory|verify|pilot [options]
Raw / legacy assets are read-only. All generated files stay in output_root.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

from omr_agent.config import REPO_ROOT, load_yaml
from omr_agent.data.pdmx import (boolean, metadata_group, preservation_signature,
                                read_mxl, relative_asset, sha256, source_profile)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def settings(path):
    cfg = load_yaml(path)
    for key in ("raw_root", "legacy_layout", "legacy_abc", "legacy_pages", "stock_converter", "output_root"):
        cfg[key] = str((REPO_ROOT / cfg[key]).resolve())
    output = Path(cfg["output_root"])
    if not output.is_relative_to(REPO_ROOT / "data/PDMX"):
        raise ValueError("Output must remain inside this repository's data/PDMX")
    output.mkdir(parents=True, exist_ok=True)
    return cfg


def connect(cfg):
    db = sqlite3.connect(Path(cfg["output_root"]) / "catalog.sqlite")
    db.row_factory = sqlite3.Row
    return db


def inventory(cfg, resume=False):
    out, raw = Path(cfg["output_root"]), Path(cfg["raw_root"])
    dbpath = out / "catalog.sqlite"
    if dbpath.exists() and not resume:
        raise ValueError("Inventory already exists; use a new output_root for a new snapshot")
    if resume and (out / "inventory.json").exists():
        raise ValueError("A completed inventory cannot be overwritten")
    source_inputs = [raw / "PDMX.csv", Path(cfg["legacy_layout"]),
                     Path(cfg["legacy_abc"]) / "manifest.jsonl",
                     Path(cfg["legacy_abc"]) / "gate.jsonl",
                     Path(cfg["legacy_pages"]) / "pages.jsonl"]
    provenance = {str(p): {"sha256": sha256(p), "bytes": p.stat().st_size} for p in source_inputs}
    db = connect(cfg)
    if resume:
        if db.execute("SELECT count(DISTINCT asset) FROM files").fetchone()[0] != 7:
            raise ValueError("Resume requires all seven completed file inventories")
        for name in ("layout", "legacy_abc", "legacy_gate", "legacy_pages", "works", "verified"):
            db.execute(f"DROP TABLE IF EXISTS {name}")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS files (asset TEXT, rel TEXT PRIMARY KEY, bytes INTEGER);
        CREATE TABLE layout (mxl TEXT, ok INTEGER, parts INTEGER, staves INTEGER, data TEXT);
        CREATE INDEX layout_mxl ON layout(mxl);
        CREATE TABLE legacy_abc (mxl TEXT, abc TEXT, status TEXT, data TEXT);
        CREATE INDEX legacy_abc_mxl ON legacy_abc(mxl);
        CREATE TABLE legacy_gate (abc TEXT, verdict TEXT, data TEXT);
        CREATE TABLE legacy_pages (source_abc TEXT, abc TEXT, image TEXT, render_exit INTEGER);
        CREATE INDEX pages_source ON legacy_pages(source_abc);
        CREATE TABLE works (id TEXT PRIMARY KEY, mxl TEXT UNIQUE, metadata_group TEXT,
            no_license_conflict INTEGER, deduplicated INTEGER, all_valid INTEGER,
            duplicate_group TEXT, legacy_grand_candidate INTEGER, metadata TEXT);
        CREATE TABLE verified (id TEXT PRIMARY KEY, status TEXT, source_group TEXT, data TEXT);
    """)
    totals = {r[0]: {"files":r[1], "bytes":r[2]} for r in db.execute("SELECT asset,count(*),sum(bytes) FROM files GROUP BY asset")} if resume else {}
    locations = [(name, raw / name) for name in ("mxl", "pdf", "mid", "data", "metadata")]
    locations += [("legacy_abc", Path(cfg["legacy_abc"])), ("legacy_pages", Path(cfg["legacy_pages"]))]
    for asset, base in locations:
        if resume:
            continue
        n = size = 0
        batch = []
        for folder, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in names:
                p = Path(folder) / name
                length = p.stat().st_size
                rel = p.relative_to(base).as_posix()
                key = f"{asset}/{rel}"
                batch.append((asset, key, length))
                n += 1; size += length
                if len(batch) >= 5000:
                    db.executemany("INSERT INTO files VALUES (?,?,?)", batch); batch.clear()
        db.executemany("INSERT INTO files VALUES (?,?,?)", batch)
        totals[asset] = {"files": n, "bytes": size}
        db.commit()
        print("inventory", asset, n, flush=True)
    with Path(cfg["legacy_layout"]).open(encoding="utf-8-sig", newline="") as stream:
        for r in csv.DictReader(stream):
            db.execute("INSERT INTO layout VALUES (?,?,?,?,?)", (relative_asset(r["mxl"]),
                int(boolean(r["ok"])), int(r["n_parts"] or 0), int(r["total_staves"] or 0), json.dumps(r)))
    for kind, filename in (("abc", "manifest.jsonl"), ("gate", "gate.jsonl")):
        with (Path(cfg["legacy_abc"]) / filename).open(encoding="utf-8") as stream:
            for line in stream:
                r = json.loads(line)
                if kind == "abc":
                    db.execute("INSERT INTO legacy_abc VALUES (?,?,?,?)", (relative_asset(r["mxl"]),
                        r.get("abc"), r["status"], json.dumps(r)))
                else:
                    db.execute("INSERT INTO legacy_gate VALUES (?,?,?)", (r["abc"], r["verdict"], json.dumps(r)))
    with (Path(cfg["legacy_pages"]) / "pages.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            r = json.loads(line)
            db.execute("INSERT INTO legacy_pages VALUES (?,?,?,?)", (r["source_abc"], r["abc_path"],
                r["image_path"], r.get("render_exit_code")))
    db.commit()
    with (raw / "PDMX.csv").open(encoding="utf-8-sig", newline="") as stream:
        for index, r in enumerate(csv.DictReader(stream), 1):
            mxl = relative_asset(r["mxl"]) if r.get("mxl") not in (None, "", "NA") else None
            sid = Path(mxl).stem if mxl else f"metadata-row-{index}"
            group = metadata_group(r)
            layout = db.execute("SELECT ok, staves FROM layout WHERE mxl=? ORDER BY rowid DESC LIMIT 1", (mxl,)).fetchone()
            legacy_grand = group in ("gm0_candidate", "keyboard_family_other") and layout is not None and layout["ok"] and layout["staves"] == 2
            db.execute("INSERT INTO works VALUES (?,?,?,?,?,?,?,?,?)", (sid, mxl, group,
                int(boolean(r.get("subset:no_license_conflict"))), int(boolean(r.get("subset:deduplicated"))),
                int(boolean(r.get("subset:all_valid"))), r.get("best_unique_arrangement"),
                int(legacy_grand), json.dumps(r, ensure_ascii=False)))
            if index % 25000 == 0:
                db.commit(); print("metadata", index, flush=True)
    db.commit()
    summary = {"created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "assets": totals,
        "inputs": provenance, "metadata_groups": dict(db.execute("SELECT metadata_group,count(*) FROM works GROUP BY metadata_group")),
        "legacy_conversion_status": dict(db.execute("SELECT status,count(*) FROM legacy_abc GROUP BY status")),
        "legacy_gate_verdicts": dict(db.execute("SELECT verdict,count(*) FROM legacy_gate GROUP BY verdict")),
        "legacy_page_render_exit": {str(k): v for k,v in db.execute("SELECT render_exit,count(*) FROM legacy_pages GROUP BY render_exit")}}
    queries = {
        "metadata_rows": "SELECT count(*) FROM works",
        "legacy_layout_rows": "SELECT count(*) FROM layout",
        "legacy_layout_duplicate_keys": "SELECT count(*) FROM (SELECT mxl FROM layout GROUP BY mxl HAVING count(*)>1)",
        "legacy_conversion_duplicate_keys": "SELECT count(*) FROM (SELECT mxl FROM legacy_abc GROUP BY mxl HAVING count(*)>1)",
        "legacy_grand_candidates": "SELECT count(*) FROM works WHERE legacy_grand_candidate=1",
        "legacy_grand_no_conflict": "SELECT count(*) FROM works WHERE legacy_grand_candidate=1 AND no_license_conflict=1",
        "legacy_grand_no_conflict_dedup": "SELECT count(*) FROM works WHERE legacy_grand_candidate=1 AND no_license_conflict=1 AND deduplicated=1",
        "missing_mxl": "SELECT count(*) FROM works w LEFT JOIN files f ON w.mxl=f.rel WHERE f.rel IS NULL",
        "missing_legacy_abc": "SELECT count(*) FROM legacy_abc a LEFT JOIN files f ON f.rel='legacy_abc/'||a.abc WHERE a.status='ok' AND f.rel IS NULL",
        "page_rows": "SELECT count(*) FROM legacy_pages",
        "page_source_files": "SELECT count(DISTINCT source_abc) FROM legacy_pages",
        "missing_page_abc": "SELECT count(*) FROM legacy_pages p LEFT JOIN files f ON f.rel='legacy_pages/'||p.abc WHERE f.rel IS NULL",
        "missing_page_images": "SELECT count(*) FROM legacy_pages p LEFT JOIN files f ON f.rel='legacy_pages/'||p.image WHERE f.rel IS NULL",
    }
    summary.update({key: db.execute(sql).fetchone()[0] for key,sql in queries.items()})
    write_json(out / "inventory.json", summary)
    write_json(out / "config.resolved.json", cfg)
    db.close()
    print(json.dumps({k:v for k,v in summary.items() if k not in ("assets","inputs")}, ensure_ascii=False, indent=2))


def verify_one(job):
    cfg, item = job
    record = {"id": item["id"], "mxl": item["mxl"], "status": "failed"}
    try:
        source = Path(cfg["raw_root"]) / relative_asset(item["mxl"])
        member, xml = read_mxl(source)
        record.update(source_profile(xml), status="ok", source_sha256=sha256(source),
                      xml_sha256=hashlib.sha256(xml).hexdigest(), root_member=member)
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def verify(cfg, workers, limit):
    db = connect(cfg)
    # Recheck every old two-staff candidate; all keyboard-family alternatives and
    # non-keyboard controls prevent the old GM0-7 assumption from becoming truth.
    rows = db.execute("SELECT id,mxl,metadata_group,legacy_grand_candidate FROM works WHERE mxl IS NOT NULL AND id NOT IN (SELECT id FROM verified)").fetchall()
    rows = [dict(r) for r in rows]
    keyboard = [r for r in rows if r["legacy_grand_candidate"] or r["metadata_group"] == "keyboard_family_other"]
    controls = sorted([r for r in rows if r["metadata_group"] == "nonpiano"],
                      key=lambda r: hashlib.sha256((cfg["seed"]+r["id"]).encode()).hexdigest())
    selected = keyboard + controls[:200]
    if limit:
        selected = sorted(selected, key=lambda r: hashlib.sha256((cfg["seed"]+r["id"]).encode()).hexdigest())[:limit]
    print("source verification jobs", len(selected), flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        # map keeps bounded input ordering, and only this process writes SQLite.
        for index, result in enumerate(pool.map(verify_one, ((cfg,r) for r in selected), chunksize=16), 1):
            db.execute("INSERT INTO verified VALUES (?,?,?,?)", (result["id"], result["status"],
                       result.get("source_group", "unreadable"), json.dumps(result, ensure_ascii=False)))
            if index % 1000 == 0:
                db.commit(); print("verified", index, flush=True)
    db.commit()
    summary = {"status": dict(db.execute("SELECT status,count(*) FROM verified GROUP BY status")),
               "source_groups": dict(db.execute("SELECT source_group,count(*) FROM verified GROUP BY source_group")),
               "scope": "All legacy two-staff GM0-7 candidates, other keyboard-family candidates, and 200 nonpiano metadata controls; bounded when --limit used",
               "human_verification": "pending", "gold_test_overlap": "not cleared; development/audit only"}
    write_json(Path(cfg["output_root"]) / "verification.json", summary)
    with (Path(cfg["output_root"]) / "verified.jsonl").open("w", encoding="utf-8") as stream:
        for row in db.execute("SELECT data FROM verified ORDER BY id"):
            stream.write(row[0]+"\n")
    db.close(); print(json.dumps(summary, ensure_ascii=False, indent=2))


def reader_checks(abc):
    from omr_agent.abc.tools import abc2xml
    result = {}
    for version in ("v238", "v245"):
        try:
            converted = abc2xml(abc, version)
            item = {"ok": converted.ok, "messages": converted.messages}
            if converted.ok:
                item["signature"] = preservation_signature(converted.output)
            result[version] = item
        except Exception as exc:
            result[version] = {"ok": False, "error": repr(exc)}
    return result


def preservation(before, after):
    return all(before[v].get("ok") and after[v].get("ok")
               and before[v].get("signature") == after[v].get("signature")
               for v in ("v238", "v245"))


def process_one(job):
    cfg, row = job
    from omr_agent.agent.operators import apply_operator
    from omr_agent.abc import musicxml, tools
    from omr_agent.eval.metrics import note_error
    folder = Path(cfg["output_root"]) / "pilot" / row["id"]
    folder.mkdir(parents=True, exist_ok=True)
    result = {"id": row["id"], "mxl": row["mxl"], "source_group": row["source_group"],
              "status": "failed", "profile": "pdmx-conservative-pilot-v1",
              "scope": "C1 line endings only; C2 four compatibility rules and piano-only conservative R51",
              "human_verification": "pending", "training_eligible": False,
              "source_sha256": row["source_sha256"], "rules": [], "conditions": {}}
    started = time.monotonic()
    try:
        src = Path(cfg["raw_root"]) / row["mxl"]
        if sha256(src) != row["source_sha256"]:
            raise ValueError("Source changed since verification")
        result["converter_sha256"] = sha256(Path(cfg["stock_converter"]))
        command = [sys.executable, "-I", "-X", "utf8", cfg["stock_converter"], *cfg["converter_flags"], str(src)]
        try:
            completed = subprocess.run(command, cwd=folder, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=cfg["timeout_seconds"])
        except subprocess.TimeoutExpired as exc:
            for name, value in (("C0.partial.abc", exc.stdout), ("conversion.stderr.txt", exc.stderr)):
                if value:
                    (folder/name).write_bytes(value.encode("utf-8") if isinstance(value,str) else value)
            result.update(status="conversion_timeout", error=str(exc))
            return result
        (folder / "conversion.stderr.txt").write_text(completed.stderr, encoding="utf-8")
        (folder / "C0.abc").write_text(completed.stdout, encoding="utf-8", newline="\n")
        result["conversion"] = {"returncode": completed.returncode, "command": command,
                                "stderr_path": str(folder / "conversion.stderr.txt")}
        if completed.returncode or not completed.stdout.strip():
            result["status"] = "conversion_failed"
            return result
        c0 = completed.stdout
        # The initial representation layer deliberately leaves music spelling/layout alone.
        c1 = c0.replace("\r\n", "\n").replace("\r", "\n")
        (folder / "C1.abc").write_text(c1, encoding="utf-8", newline="\n")
        checks0, checks1 = reader_checks(c0), reader_checks(c1)
        result["conditions"]["C0"] = {"checks": checks0, "sha256": sha256(folder / "C0.abc")}
        result["conditions"]["C1"] = {"checks": checks1, "sha256": sha256(folder / "C1.abc"),
                                      "representation_rules": ["line_endings_only"]}
        current, checks = c1, checks1
        rules = cfg["compatibility_rules"] + (cfg["structural_rules"] if row["source_group"] == "source_piano_solo_2staff" else [])
        for rule in rules:
            try:
                proposal, log = apply_operator(current, rule)
                if proposal == current:
                    result["rules"].append({"rule": rule, "status": "unchanged", "log": log})
                    continue
                candidate_checks = reader_checks(proposal)
                kept = preservation(checks, candidate_checks)
                result["rules"].append({"rule": rule, "status": "kept_reader_checked" if kept else "held_for_review",
                                         "log": log, "checks_after": candidate_checks})
                (folder / f"proposal_{rule}.abc").write_text(proposal, encoding="utf-8", newline="\n")
                if kept:
                    current, checks = proposal, candidate_checks
            except Exception as exc:
                result["rules"].append({"rule": rule, "status": "rule_failed", "error": repr(exc)})
        (folder / "C2.abc").write_text(current, encoding="utf-8", newline="\n")
        result["conditions"]["C2"] = {"checks": checks, "sha256": sha256(folder / "C2.abc")}
        result["c2_changed"] = current != c1
        result["reader_preservation_c1_c2"] = preservation(checks1, checks)
        # Actual second pass, rather than inferring idempotence from a regex rule name.
        repeated = current
        for rule in rules:
            repeated, _ = apply_operator(repeated, rule)
        result["processor_fixed_point"] = repeated == current
        # Strict source event comparison is diagnostic; measure/part mapping can differ.
        try:
            _, source_xml = read_mxl(src)
            source_view = musicxml.parse(source_xml)
            for condition, text in (("C0", c0), ("C1", c1), ("C2", current)):
                converted = tools.abc2xml(text)
                view = musicxml.parse(converted.output) if converted.ok else None
                result["conditions"][condition]["strict_source_event_difference"] = note_error(view, source_view)
        except Exception as exc:
            result["source_comparison_error"] = repr(exc)
        # Keep all renderer messages, including layout errors; do not use filtered judge counts.
        for condition in ("C0", "C1", "C2"):
            render_folder = folder / f"render_{condition}"
            render_folder.mkdir(exist_ok=True)
            rendered = subprocess.run([tools.paths()["abcm2ps"], "-k", "32768", "-g", "-O", "score.svg", str(folder/f"{condition}.abc")],
                cwd=render_folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            messages = rendered.stdout + rendered.stderr
            (render_folder / "messages.txt").write_text(messages, encoding="utf-8")
            result["conditions"][condition]["render"] = {"returncode": rendered.returncode,
                "svg_files": len(list(render_folder.glob("*.svg"))),
                "error_lines": [line for line in messages.splitlines() if "error:" in line.lower()],
                "warning_lines": [line for line in messages.splitlines() if "warning:" in line.lower()]}
        result["status"] = "processed" if all(checks[v].get("ok") for v in checks) else "processed_unreadable"
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        result["seconds"] = round(time.monotonic()-started, 3)
        write_json(folder / "result.json", result)
    return result


def pilot(cfg, workers, per_group):
    db = connect(cfg)
    items = []
    sql = """SELECT w.id,w.mxl,w.metadata_group,v.source_group,v.data,a.abc FROM works w
             JOIN verified v ON w.id=v.id LEFT JOIN legacy_abc a ON a.rowid=(SELECT max(rowid) FROM legacy_abc WHERE mxl=w.mxl)
             WHERE v.status='ok' AND w.no_license_conflict=1 AND w.all_valid=1 AND w.deduplicated=1"""
    by_group = {}
    for row in db.execute(sql):
        item = {**dict(row), **json.loads(row["data"])}
        by_group.setdefault(item["source_group"], []).append(item)
    for group, rows in sorted(by_group.items()):
        rows.sort(key=lambda r: hashlib.sha256((cfg["seed"]+r["id"]).encode()).hexdigest())
        items.extend(rows[:per_group])
    db.close()
    out = Path(cfg["output_root"])
    selection = out / "pilot_selection.json"
    if selection.exists():
        raise ValueError("Pilot already selected; preserve it and use a new output_root for another version")
    write_json(selection, [{k:r[k] for k in ("id","mxl","source_group","source_sha256")} for r in items])
    if not items:
        raise ValueError("No eligible verified samples")
    print("pilot samples", len(items), flush=True)
    # A local source snapshot binds the generated artifacts to the implementation.
    snapshot = out / "implementation"
    source_files = [REPO_ROOT/"scripts/pdmx_intake.py", REPO_ROOT/"configs/pdmx.yaml",
                    *list((REPO_ROOT/"src/omr_agent").rglob("*.py")), Path(cfg["stock_converter"])]
    hashes = {}
    for src in source_files:
        rel = src.relative_to(REPO_ROOT)
        dest = snapshot / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        hashes[rel.as_posix()] = sha256(src)
    write_json(out / "implementation_sha256.json", hashes)
    results = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(process_one, ((cfg,r) for r in items), chunksize=1):
            results.append(result)
            print(result["id"], result["source_group"], result["status"], flush=True)
    with (out/"pilot_results.jsonl").open("w",encoding="utf-8") as stream:
        for result in results:
            stream.write(json.dumps(result,ensure_ascii=False)+"\n")
    summary = {"samples":len(results), "groups":dict(Counter(r["source_group"] for r in results)),
        "status":dict(Counter(r["status"] for r in results)),
        "changed_c2":sum(r.get("c2_changed",False) for r in results),
        "rule_outcomes":dict(Counter(x["status"] for r in results for x in r["rules"])),
        "human_verification":"pending", "release_status":"not certified", "training_eligible":False,
        "limits":["Small deterministic development pilot, not occurrence-rate evidence",
                  "D2 rule migration is incomplete; C1 is line-ending normalization only",
                  "Instrument names/programs are source evidence, not human verification",
                  "Gold/test content overlap not cleared; no training split assigned",
                  "Reader-level preservation does not establish source or engraving correctness"]}
    write_json(out/"pilot_summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("command", choices=("inventory", "verify", "pilot"))
    parser.add_argument("--config", default=str(REPO_ROOT / "configs/pdmx.yaml"))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--per-group", type=int, default=8)
    parser.add_argument("--resume-inventory", action="store_true", help="Resume a failed metadata import, reusing all seven completed file inventories")
    args = parser.parse_args()
    cfg = settings(args.config)
    if args.command == "inventory":
        inventory(cfg, args.resume_inventory)
    elif args.command == "verify":
        verify(cfg, args.workers, args.limit)
    else:
        pilot(cfg, args.workers, args.per_group)


if __name__ == "__main__":
    main()
