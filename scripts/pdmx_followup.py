"""Background diagnosis and portable team development bundle for PDMX intake.

Writes status.json after each stage; preserves the completed intake unchanged.
The bundle is for manual review / adapter smoke tests, never certified training.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import datetime as dt
import json
from pathlib import Path
import shutil
import sqlite3
import traceback

from omr_agent.abc import musicxml, tools
from omr_agent.config import REPO_ROOT
from omr_agent.data.pdmx import read_mxl, relative_asset, sha256, xml_root
from pdmx_intake import settings, write_json


def stamp():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat()


def note_objects(xml):
    root = xml_root(xml)
    return [e for p in root.findall("part") for m in p.findall("measure") for e in m.findall("note")]


def node(e):
    return {"tag":e.tag, "attributes":dict(e.attrib), "text":(e.text or "").strip(),
            "children":[node(c) for c in e]}


def event_record(event, count):
    return {**{k:str(v) for k,v in asdict(event).items()}, "count":count}


def diagnose(cfg, out, status):
    intake = Path(cfg["output_root"])
    rows = [json.loads(line) for line in (intake/"pilot_results.jsonl").read_text(encoding="utf-8").splitlines()]
    diagnostics = []
    for index, row in enumerate(rows, 1):
        folder = intake/"pilot"/row["id"]
        record = {"id":row["id"], "source_group":row["source_group"], "held_proposals":[], "renderer":{}}
        for rule in row["rules"]:
            if rule["status"] != "held_for_review":
                continue
            proposal = {"rule":rule["rule"], "readers":{}}
            for version in ("v238","v245"):
                before = tools.abc2xml((folder/"C1.abc").read_text(encoding="utf-8"), version)
                after = tools.abc2xml((folder/f"proposal_{rule['rule']}.abc").read_text(encoding="utf-8"), version)
                if not before.ok or not after.ok:
                    proposal["readers"][version] = {"before_ok":before.ok,"after_ok":after.ok}
                    continue
                first, second = note_objects(before.output), note_objects(after.output)
                changes = [{"note_index":i, "before":node(a), "after":node(b)}
                           for i,(a,b) in enumerate(zip(first,second)) if node(a)!=node(b)]
                proposal["readers"][version] = {"before_notes":len(first), "after_notes":len(second),
                    "changed_notes":len(changes), "examples":changes[:10],
                    "added_or_removed_children":dict(Counter(
                        c["tag"] for change in changes for c in change["before"]["children"]
                        if c not in change["after"]["children"]))}
            record["held_proposals"].append(proposal)
        for condition, data in row["conditions"].items():
            r = data.get("render",{})
            record["renderer"][condition] = {"returncode":r.get("returncode"),
                "errors":r.get("error_lines",[]), "warnings":r.get("warning_lines",[])}
        delta = row["conditions"].get("C0",{}).get("strict_source_event_difference")
        record["strict_source_event_difference"] = delta
        if delta:
            _, xml = read_mxl(Path(cfg["raw_root"])/relative_asset(row["mxl"]))
            source = musicxml.parse(xml)
            converted = tools.abc2xml((folder/"C0.abc").read_text(encoding="utf-8"))
            target = musicxml.parse(converted.output)
            def reduced(notes, mode):
                result = Counter()
                for e,n in notes.items():
                    key = (e.onset,e.staff,e.step,e.alter,e.octave,e.grace,e.duration,e.ties)
                    if mode == "midi":
                        key = (e.measure,e.onset,e.staff,e.midi,e.grace,e.duration,e.ties)
                    result[key] += n
                return result
            record["source_difference_diagnostic"] = {
                "source_measures":source.n_measures,"c0_measures":target.n_measures,
                "source_notes":sum(source.notes.values()),"c0_notes":sum(target.notes.values()),
                "equal_when_measure_index_removed":reduced(source.notes,"no_measure")==reduced(target.notes,"no_measure"),
                "equal_when_pitch_spelling_replaced_by_midi":reduced(source.notes,"midi")==reduced(target.notes,"midi"),
                "source_only_examples":[event_record(e,n) for e,n in (source.notes-target.notes).items()][:20],
                "c0_only_examples":[event_record(e,n) for e,n in (target.notes-source.notes).items()][:20]}
        diagnostics.append(record)
        status("diagnose", index, len(rows))
    write_json(out/"diagnostics.json",diagnostics)
    summary = {"samples":len(rows),"held_proposals":sum(len(r["held_proposals"]) for r in diagnostics),
        "c0_render_nonzero":sum(r["renderer"]["C0"]["returncode"]!=0 for r in diagnostics),
        "strict_source_event_nonzero":sum(bool(r["strict_source_event_difference"]) for r in diagnostics),
        "c0_renderer_error_kinds":dict(Counter(
            line.split("error:",1)[-1].strip() for r in diagnostics for line in r["renderer"]["C0"]["errors"]))}
    write_json(out/"diagnostic_summary.json",summary)
    return rows,diagnostics,summary


def bundle(cfg, out, rows, diagnostics, status):
    intake = Path(cfg["output_root"])
    destination = out/"pdmx-dev-v0"
    if destination.exists():
        raise ValueError("A completed development bundle already exists; use a new job directory")
    pending = out/"bundle.building"
    pending.mkdir()
    db = sqlite3.connect(f"file:{(intake/'catalog.sqlite').as_posix()}?mode=ro",uri=True)
    manifest = []
    hashes = {}
    for index,(row,diag) in enumerate(zip(rows,diagnostics),1):
        sid = row["id"]
        meta_json = db.execute("SELECT metadata FROM works WHERE id=?",(sid,)).fetchone()[0]
        meta = json.loads(meta_json)
        sample = pending/"samples"/sid
        sample.mkdir(parents=True)
        def copy(src, rel):
            dest = pending/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
            hashes[rel] = sha256(dest)
            return rel
        mxl = copy(Path(cfg["raw_root"])/relative_asset(row["mxl"]),f"samples/{sid}/source.mxl")
        if hashes[mxl] != row["source_sha256"]:
            raise ValueError(f"Source changed: {sid}")
        pdf = None
        if meta.get("pdf") not in (None,"","NA"):
            source_pdf = Path(cfg["raw_root"])/relative_asset(meta["pdf"])
            if source_pdf.is_file():
                pdf = copy(source_pdf,f"samples/{sid}/source.pdf")
        candidates = {c:copy(intake/"pilot"/sid/f"{c}.abc",f"samples/{sid}/{c}.abc") for c in ("C0","C1","C2")}
        write_json(sample/"diagnostic.json",diag)
        hashes[f"samples/{sid}/diagnostic.json"] = sha256(sample/"diagnostic.json")
        # Candidate renders are useful for tool smoke tests, never source-image gold.
        images = [copy(p,f"samples/{sid}/candidate_render/{p.name}")
                  for p in sorted((intake/"pilot"/sid/"render_C0").glob("*.svg"))]
        manifest.append({"sample_id":sid,"source_id":Path(meta.get("metadata",sid)).stem,
            "title":meta.get("title"),"source_group":row["source_group"],
            "source_mxl":mxl,"source_pdf":pdf,"candidates":candidates,"candidate_render_svg":images,
            "reference_abc":None,"source_pdf_alignment":"unverified",
            "candidate_render_origin":"C0 self-render, not independent source evidence",
            "upstream_license":meta.get("license"),"upstream_license_url":meta.get("license_url"),
            "upstream_license_conflict":meta.get("license_conflict"),
            "training_eligible":False,"evaluation_eligible":False,
            "permitted_uses":["internal_manual_review","adapter_smoke_test"],
            "split":"observed_development","gold_content_dedup":"pending",
            "human_verification":"pending","source_event_difference":diag["strict_source_event_difference"],
            "renderer_returncode":diag["renderer"]["C0"]["returncode"],
            "held_rules":[p["rule"] for p in diag["held_proposals"]]})
        status("bundle",index,len(rows))
    db.close()
    with (pending/"manifest.jsonl").open("w",encoding="utf-8") as stream:
        for row in manifest:
            stream.write(json.dumps(row,ensure_ascii=False)+"\n")
    hashes["manifest.jsonl"] = sha256(pending/"manifest.jsonl")
    (pending/"README.md").write_text(
        "# PDMX team development bundle v0\n\n"
        "48 observed development samples for Paper D review and Paper A adapter smoke tests.\n"
        "All manifest paths are relative to this directory. Copy this entire directory to another machine.\n"
        "Source PDFs are supplied for manual review; page/measure alignment is unverified.\n"
        "C0-generated SVGs are candidate renders, not independent images or gold references.\n"
        "C1 only normalizes line endings; C2 is a small conservative rule subset.\n"
        "No sample is cleared for training or formal evaluation. No benchmark claims.\n"
        "Instrument verification, field correctness, content deduplication and license review remain pending.\n"
        "Upstream per-sample license metadata is preserved; this bundle grants no new license.\n"
        "Use source_mxl/source_pdf as observations and candidates as provisional outputs. reference_abc is null.\n",
        encoding="utf-8")
    hashes["README.md"] = sha256(pending/"README.md")
    write_json(pending/"SHA256.json",hashes)
    write_json(pending/"datasheet.json",{"version":"pdmx-dev-v0","created_at":stamp(),
        "samples":len(manifest),"source_pdfs":sum(bool(r["source_pdf"]) for r in manifest),
        "groups":dict(Counter(r["source_group"] for r in manifest)),
        "training_eligible":False,"evaluation_eligible":False,"release_status":"internal development only"})
    # Verify the portable manifest and all file checksums before publishing the directory.
    for rel,digest in hashes.items():
        if sha256(pending/relative_asset(rel))!=digest:
            raise ValueError(f"Bundle checksum mismatch: {rel}")
    pending.rename(destination)
    return destination


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument("--config",default=str(REPO_ROOT/"configs/pdmx.yaml"))
    parser.add_argument("--job-dir",required=True)
    args=parser.parse_args()
    cfg=settings(args.config)
    out=Path(args.job_dir).resolve()
    if not out.is_relative_to(REPO_ROOT/"data/PDMX"):
        raise ValueError("Job output must remain under data/PDMX")
    out.mkdir(parents=True,exist_ok=True)
    if (out/"status.json").exists():
        raise ValueError("Existing job output is immutable; choose a new job directory")
    def status(stage,current=0,total=0,**extra):
        value={"updated_at":stamp(),"state":"running","stage":stage,"current":current,"total":total,**extra}
        temporary=out/"status.next.json"
        write_json(temporary,value)
        temporary.replace(out/"status.json")
        if current==total or current%8==0:
            print(json.dumps(value,ensure_ascii=False),flush=True)
    try:
        status("starting")
        rows,diagnostics,summary=diagnose(cfg,out,status)
        status("diagnosis_complete",**summary)
        dataset=bundle(cfg,out,rows,diagnostics,status)
        status("complete",state="complete",bundle_path=str(dataset),summary=summary)
    except Exception:
        status("failed",state="failed",error=traceback.format_exc())
        raise


if __name__=="__main__":
    main()
