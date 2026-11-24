"""Read-only portable bundle loader; candidate outputs never become gold implicitly."""
import argparse,json
from pathlib import Path,PurePosixPath
from omr_agent.data.pdmx import sha256
def asset(root,relative):
    if not isinstance(relative,str) or not relative:raise ValueError("Missing relative path")
    name=relative.replace("\\","/");p=PurePosixPath(name);root=Path(root).resolve()
    if p.is_absolute() or ":" in name or ".." in p.parts:raise ValueError("Unsafe path")
    path=(root/name).resolve()
    if not path.is_relative_to(root) or not path.is_file():raise ValueError("Missing or escaping asset")
    return path
def load_bundle(root,purpose="development"):
    if purpose not in ("development","training","evaluation"):raise ValueError("Unknown purpose")
    root=Path(root).resolve()
    rows=[json.loads(s) for s in (root/"manifest.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    if not rows:raise ValueError("Empty manifest")
    seen=set();references=[]
    for r in rows:
        sid=r.get("sample_id")
        if not isinstance(sid,str) or not sid or sid in seen:raise ValueError("Missing or duplicate ID")
        seen.add(sid)
        if purpose!="development":
            key="training_eligible" if purpose=="training" else "evaluation_eligible"
            if r.get(key) is not True:raise ValueError("Usage not cleared")
            if r.get("gold_content_dedup")!="cleared" or not r.get("reference_abc"):raise ValueError("Gold/dedup not cleared")
            if not r.get("split") or r["split"]=="observed_development":raise ValueError("Formal split not assigned")
        c=r.get("candidates",{})
        if not all(c.get(k) for k in ("C0","C1","C2")):raise ValueError("Missing conditions")
        paths=[r.get("source_mxl"),*c.values(),*r.get("candidate_render_svg",[])]
        if r.get("source_pdf"):paths.append(r["source_pdf"])
        if r.get("image_png"):paths.append(r["image_png"])
        if r.get("reference_abc"):paths.append(r["reference_abc"])
        for rel in paths:asset(root,rel)
        references.extend(paths)
    hashes=json.loads((root/"SHA256.json").read_text(encoding="utf-8"))
    if hashes.get("manifest.jsonl")!=sha256(root/"manifest.jsonl"):raise ValueError("Manifest checksum mismatch")
    if any(rel not in hashes for rel in references):raise ValueError("Asset checksum missing")
    for rel,digest in hashes.items():
        if sha256(asset(root,rel))!=digest:raise ValueError("Checksum mismatch: "+rel)
    return rows
def development_input(root,row,condition="C0"):
    if condition not in ("C0","C1","C2"):raise ValueError("Unknown condition")
    return dict(sample_id=row["sample_id"],
        source_pdf=asset(root,row["source_pdf"]) if row.get("source_pdf") else None,
        image_png=asset(root,row["image_png"]) if row.get("image_png") else None,
        image_origin=row.get("image_origin"),
        candidate_abc=asset(root,row["candidates"][condition]),
        candidate_render_svg=[asset(root,p) for p in row.get("candidate_render_svg",[])],
        reference_abc=None,allowed_use="internal development only")
def main():
    p=argparse.ArgumentParser();p.add_argument("root")
    p.add_argument("--purpose",choices=("development","training","evaluation"),default="development")
    a=p.parse_args();rows=load_bundle(a.root,a.purpose)
    print(json.dumps(dict(samples=len(rows),purpose=a.purpose,hashes_verified=True)))
if __name__=="__main__":main()
