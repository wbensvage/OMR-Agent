"""Checked candidate routing entry. Never a formal dataset authorization."""
import argparse,json,hashlib
from pathlib import Path
from omr_agent.data.pdmx_bundle import asset,load_bundle
from omr_agent.data.pdmx_bundle_audit import audit_bundle_rows
ROUTES={"quarantine_pending_overlap_review","piano_quality_review_pending","source_scope_review_pending"}
def load_current_candidates(repo_root,pointer="data/PDMX/current_candidate_manifest.json"):
    repo_root=Path(repo_root).resolve()
    receipt=json.loads(asset(repo_root,pointer).read_text(encoding="utf-8"))
    path=asset(repo_root,receipt["manifest"])
    if hashlib.sha256(path.read_bytes()).hexdigest()!=receipt.get("sha256"):raise ValueError("Candidate manifest checksum mismatch")
    rows=[json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]
    if not rows:raise ValueError("Empty candidate manifest")
    seen=set()
    for r in rows:
        sid=r.get("sample_id")
        if not isinstance(sid,str) or not sid or sid in seen:raise ValueError("Missing or duplicate candidate ID")
        seen.add(sid)
        if r.get("route") not in ROUTES:raise ValueError("Unknown candidate route")
        if not r.get("near_candidate_component_id"):raise ValueError("Missing candidate component")
        if r.get("training_eligible") is not False or r.get("evaluation_eligible") is not False:
            raise ValueError("Routing manifest cannot grant training or evaluation")
    return rows,receipt
def inspect_bundle(repo_root,bundle_root):
    quality,receipt=load_current_candidates(repo_root)
    rows=load_bundle(bundle_root)
    overlay=audit_bundle_rows(rows,quality)
    return dict(candidate_manifest=receipt["manifest"],candidate_sha256=receipt["sha256"],
        bundle=str(Path(bundle_root).resolve()),rows=overlay,
        usage="Internal development routing only; formal training/evaluation not authorized")
def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument("repo_root",type=Path);parser.add_argument("bundle_root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise ValueError("Output exists; choose new artifact")
    result=inspect_bundle(args.repo_root,args.bundle_root)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(dict(rows=len(result["rows"]),candidate_sha256=result["candidate_sha256"],formal_use=False)))
if __name__=="__main__":main()
