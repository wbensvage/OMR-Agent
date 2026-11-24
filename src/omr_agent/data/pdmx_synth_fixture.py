"""Fixed official synthetic training fixture, development IO only."""
import argparse,json,re
from pathlib import Path
from PIL import Image
from omr_agent.data.pdmx_bundle import asset
from omr_agent.data.pdmx import sha256
def load_synth_fixture(root,*,expected_revision,purpose="development"):
    if purpose!="development":raise ValueError("Fixture permits development only")
    root=Path(root).resolve()
    if not re.fullmatch(r"[0-9a-f]{40}",expected_revision):raise ValueError("Full fixed revision required")
    receipt=json.loads(asset(root,"receipt.json").read_text(encoding="utf-8"))
    if receipt.get("repository")!="guangyangmusic/PDMX-Synth" or receipt.get("revision")!=expected_revision or receipt.get("split")!="train":
        raise ValueError("Pinned source or split mismatch")
    hashes=json.loads(asset(root,"SHA256.json").read_text(encoding="utf-8"))
    if hashes.get("manifest.jsonl")!=sha256(asset(root,"manifest.jsonl")):raise ValueError("Manifest checksum mismatch")
    rows=[json.loads(s) for s in asset(root,"manifest.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    if not rows or len(rows)!=receipt.get("rows"):raise ValueError("Fixture row count mismatch")
    seen=set()
    for row in rows:
        sid=row.get("sample_id")
        if not isinstance(sid,str) or not sid or sid in seen:raise ValueError("Missing or duplicate fixture ID")
        seen.add(sid)
        if row.get("revision")!=expected_revision or row.get("official_split")!="train" or row.get("raw_parquet_sha256")!=receipt.get("raw_sha256"):
            raise ValueError("Row provenance mismatch")
        if row.get("training_eligible") is not False or row.get("evaluation_eligible") is not False or row.get("already_observed_development") is not True:
            raise ValueError("Fixture cannot grant formal eligibility")
        if type(row.get("row_in_shard")) is not int or row["row_in_shard"]<0:raise ValueError("Invalid shard coordinate")
        for field,digest_field in (("image","image_sha256"),("official_transcription","transcription_sha256")):
            rel=row[field];path=asset(root,rel)
            if hashes.get(rel)!=row[digest_field] or sha256(path)!=row[digest_field]:raise ValueError("Asset checksum mismatch")
        with Image.open(asset(root,row["image"])) as img:
            if img.size!=(row["width"],row["height"]) or img.format!=row["image_format"]:raise ValueError("Image metadata mismatch")
    for rel,digest in hashes.items():
        if sha256(asset(root,rel))!=digest:raise ValueError("Checksum mismatch")
    return rows
def synth_development_input(root,row):
    return dict(sample_id=row["sample_id"],image=asset(root,row["image"]),candidate_abc=asset(root,row["official_transcription"]),
        image_origin=row["image_origin"],revision=row["revision"],reference_abc=None,
        source_scope="Official mixed-scope synthetic train sample; instrument identity not inferred",
        allowed_use="Internal development IO only")
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("root",type=Path);p.add_argument("--revision",required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError("Output exists")
    rows=load_synth_fixture(a.root,expected_revision=a.revision)
    result=dict(rows=[{k:str(v) if isinstance(v,Path) else v for k,v in synth_development_input(a.root,r).items()} for r in rows],formal_use=False)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(dict(rows=len(rows),formal_use=False)))
if __name__=="__main__":main()
