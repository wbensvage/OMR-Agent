"""One exact local research-data release. No model or generic formal/test authorization."""
import hashlib,json
from pathlib import Path
TRAIN_SHA="bbbc2dc94bde931ce53e0ed41855a8259d42f57323924efdfde567b763626fea"
EVAL_SHA="72e9b7fc82059b7226aea2dc24cf0d060265cc3443c80498e991c1ae9986cd5f"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def readlines(p):return [json.loads(s) for s in Path(p).read_text(encoding="utf8").splitlines() if s.strip()]
def local_asset(repo,path):
    p=Path(path).resolve()
    if not p.is_relative_to(repo) or not p.is_file():raise ValueError("Missing or escaping local reference")
    return p
def validate_eval_row(row,accepted):
    ref=accepted.get(row["sample_id"])
    if ref is None or row.get("status")!="ACCEPTED":raise ValueError("Held/unknown unit cannot enter accepted evaluation")
    if row["image_sha256"]!=ref["image_sha256"] or row["target_sha256"]!=ref["label_sha256"]:raise ValueError("Evaluation image/target differs from parent-signed reference")
def release_info(release_root,*,expected_sha256):
    root=Path(release_root).resolve();path=root/"RELEASE.json"
    if sha(path)!=expected_sha256:raise ValueError("Release SHA mismatch")
    d=json.loads(path.read_text(encoding="utf8"));repo=Path(d["repo_root"]).resolve()
    for name,want in (("train_parent",TRAIN_SHA),("eval_parent",EVAL_SHA)):
        p=local_asset(repo,d[name]["path"])
        if d[name]["sha256"]!=want or sha(p)!=want:raise ValueError("Parent purpose receipt mismatch")
    for name in ("rows","held"):
        p=(root/d[name]["path"]).resolve()
        if not p.is_relative_to(root) or sha(p)!=d[name]["sha256"]:raise ValueError("Release row/held manifest differs")
    for path,want in d["code_assets"].items():
        if sha(local_asset(repo,path))!=want:
            from omr_agent.data.pdmx_research_data_access import authorized_legacy_dependency_transition
            if not authorized_legacy_dependency_transition(repo,path,want):raise ValueError("Release loader dependency changed outside authorized current-hold migration")
            d.setdefault("_current_policy_legacy_transitions",[]).append(path)
    for rel,want in d["attribution_assets"].items():
        p=(root/rel).resolve()
        if not p.is_relative_to(root) or sha(p)!=want:raise ValueError("Attribution notice changed")
    train=json.loads(local_asset(repo,d["train_parent"]["path"]).read_text(encoding="utf8"))
    evaluation=json.loads(local_asset(repo,d["eval_parent"]["path"]).read_text(encoding="utf8"))
    if train["purpose"]!="research_training_baseline" or evaluation["purpose"]!="research_synthetic_fixed_reference_evaluation":raise ValueError("Signed purposes differ")
    for key in ("accepted","held"):
        p=local_asset(repo,evaluation[key+"_manifest"])
        if sha(p)!=evaluation[key+"_manifest_sha256"]:raise ValueError("Signed evaluation index changed")
    return root,repo,d,evaluation
def load_release(release_root,*,expected_sha256,split,condition,purpose,current_policy_sha256=None):
    if split not in ("train","validation","synthetic_eval"):raise ValueError("No finaltest/generic formal split")
    required={"train":"research_training_baseline","validation":"development_validation","synthetic_eval":"research_synthetic_fixed_reference_evaluation"}[split]
    if purpose!=required:raise ValueError("Purpose is not authorized for split")
    if (split=="synthetic_eval" and condition!="fixed_reference") or (split!="synthetic_eval" and condition not in ("C0","S7_C2")):raise ValueError("Condition/role mismatch")
    # Verify immutable release header then enforce current hold before code-asset or Dataset/payload loads.
    info_path=Path(release_root).resolve()/"RELEASE.json"
    if sha(info_path)!=expected_sha256:raise ValueError("Release SHA mismatch")
    preview=json.loads(info_path.read_text(encoding="utf8"))
    from omr_agent.data.pdmx_research_data_access import enforce_current_use
    policy_receipt=enforce_current_use(preview["repo_root"],split=split,purpose=purpose,current_policy_sha256=current_policy_sha256)
    root,repo,d,evaluation=release_info(release_root,expected_sha256=expected_sha256)
    rows=[r for r in readlines(root/d["rows"]["path"]) if r["split"]==split and r["condition"]==condition]
    expected={"train":32,"validation":16,"synthetic_eval":249}[split]
    if len(rows)!=expected or len({r["sample_id"] for r in rows})!=expected:raise ValueError("Fixed split denominator or IDs differ")
    ds=None
    if split!="synthetic_eval":
        from omr_agent.data.pdmx_research_data_access import load_research_view
        ds,receipt=load_research_view(repo,acceptance_sha256=TRAIN_SHA,condition=condition,split="train" if split=="train" else "val",purpose=purpose)
        checked={r["sample_id"]:r for r in receipt["actual_rows"]}
    else:
        accepted={r["unit_id"]:r for r in readlines(evaluation["accepted_manifest"])}
    from PIL import Image
    for r in rows:
        image=local_asset(repo,r["image"]);target=local_asset(repo,r["target"])
        if sha(image)!=r["image_sha256"] or sha(target)!=r["target_sha256"]:raise ValueError("Referenced image/target changed")
        if split=="synthetic_eval":validate_eval_row(r,accepted)
        elif r["sample_id"] not in checked or checked[r["sample_id"]]["image_sha256"]!=r["image_sha256"] or checked[r["sample_id"]]["label_sha256"]!=r["target_sha256"]:raise ValueError("Official role differs from signed purpose bridge")
        with Image.open(image) as im:im.load()
        # Read frozen target bytes only; no parse, tokenization, rules, metric or model.
        target.read_bytes().decode("utf8")
    return {"rows":rows,"dataset":ds,"receipt":{"split":split,"condition":condition,"purpose":purpose,"rows":len(rows),"release_sha256":expected_sha256,"CPU_image_target_read_success":True,"formal_training_launch":False,"source_PDF_gold":False,"literal_untouched_test":False,"public_release":False,"held_included":0,**policy_receipt,"legacy_loader_migration":d.get("_current_policy_legacy_transitions",[])}}
def main():
    import argparse,socket,os
    p=argparse.ArgumentParser(__doc__)
    for name in ("release","release-sha","split","condition","purpose","output"):p.add_argument("--"+name,required=True)
    p.add_argument("--current-policy-sha")
    a=p.parse_args();out=Path(a.output)
    if out.exists():raise ValueError("Refuse overwrite")
    def blocked(*args,**kw):raise RuntimeError("Offline release CLI")
    socket.create_connection=blocked;socket.socket.connect=blocked;socket.getaddrinfo=blocked
    os.environ.update(HF_HUB_OFFLINE="1",HF_DATASETS_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    result=load_release(a.release,expected_sha256=a.release_sha,split=a.split,condition=a.condition,purpose=a.purpose,current_policy_sha256=a.current_policy_sha)
    out.write_text(json.dumps(result["receipt"],indent=2),encoding="utf8")
    print(json.dumps(result["receipt"]))
if __name__=="__main__":main()
