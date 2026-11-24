"""Exact parent-signed research baseline access; does not authorize formal training or final tests."""
import argparse,hashlib,json,os,ast,sys
from pathlib import Path
TRUSTED_ACCEPTANCE_SHA256="bbbc2dc94bde931ce53e0ed41855a8259d42f57323924efdfde567b763626fea"
ACCEPTANCE_REL="data/PDMX/parent_delivery_acceptance_20261121_01/research_data_acceptance.json"
PACKAGE_REL="data/PDMX/legato_offline_engineering_handoff_20261120_01/package"
AUDIT_REL="data/PDMX/official_research_data_acceptance_20261121_01"
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def acceptance(repo_root,*,acceptance_sha256):
    root=Path(repo_root).resolve()
    if acceptance_sha256!=TRUSTED_ACCEPTANCE_SHA256:raise ValueError("Untrusted parent acceptance SHA")
    path=root/ACCEPTANCE_REL
    if digest(path)!=acceptance_sha256:raise ValueError("Parent acceptance content differs")
    signed=json.loads(path.read_text(encoding="utf8"))
    if signed.get("purpose")!="research_training_baseline" or signed.get("decision")!="ACCEPT_EXACT32_ONLY":raise ValueError("Wrong signed scope")
    allowed={r["sample_id"]:r for r in signed["allowed_rows"]}
    if len(allowed)!=32 or len(signed["allowed_rows"])!=32:raise ValueError("Exactly32 unique signed rows required")
    audit=root/AUDIT_REL
    for file,key in (("acceptance_rows.jsonl","acceptance_rows_sha256"),("executable_accept_reject_manifest.json","executable_manifest_sha256")):
        if digest(audit/file)!=signed[key]:raise ValueError("Signed audit changed")
    for p,h in signed["attribution_sha256"].items():
        actual=Path(p).resolve()
        if not actual.is_relative_to(root) or digest(actual)!=h:raise ValueError("Attribution changed or escaped")
    signed["_verified_audit_rows"]=[json.loads(s) for s in (audit/"acceptance_rows.jsonl").read_text(encoding="utf8").splitlines() if s.strip()]
    return root,signed,allowed
CURRENT_POLICY_REL="data/PDMX/research_current_use_hold_20261121_02/PARENT_CURRENT_RESEARCH_USE_HOLD.json"
TRUSTED_CURRENT_POLICY_SHA256="3a539fcedf5379046a7060f541dd7f0f5c547de631919406c9984174db117814"
class CurrentResearchUseHeld(ValueError):
    """Current parent policy holds the entire historical train32; no filtering fallback."""
    pass

def normalized_loader_ast_sha256(path):
    tree=ast.parse(Path(path).read_text(encoding="utf8"))
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id=="TRUSTED_CURRENT_POLICY_SHA256":
            if not isinstance(node.value,ast.Constant) or not isinstance(node.value.value,str):raise ValueError("CURRENT_POLICY_SHA_ASSIGNMENT_NOT_LITERAL")
            node.value=ast.Constant(value="__PARENT_CURRENT_POLICY_SHA_MASK__")
    return hashlib.sha256(ast.dump(tree,include_attributes=False).encode("utf8")).hexdigest()

def verify_current_loader_implementations(root,policy):
    schema=str(sys.version_info.major)+"."+str(sys.version_info.minor)
    expected=policy.get("current_loader_normalized_AST_SHA256",{}).get(schema)
    required={"src/omr_agent/data/pdmx_research_data_access.py","src/omr_agent/data/pdmx_research_benchmark_release.py"}
    if not isinstance(expected,dict) or set(expected)!=required:raise ValueError("UNSUPPORTED_OR_INCOMPLETE_CURRENT_LOADER_AST_SCHEMA:"+schema)
    for rel,want in expected.items():
        actual=(root/rel).resolve()
        if not actual.is_relative_to(root) or not actual.is_file() or normalized_loader_ast_sha256(actual)!=want:
            raise ValueError("CURRENT_RESEARCH_LOADER_IMPLEMENTATION_DRIFT:"+rel)

def current_use_policy(repo_root,*,current_policy_sha256=None):
    wanted=TRUSTED_CURRENT_POLICY_SHA256 if current_policy_sha256 is None else current_policy_sha256
    if wanted!=TRUSTED_CURRENT_POLICY_SHA256:raise ValueError("UNKNOWN_CURRENT_RESEARCH_USE_POLICY_SHA")
    root=Path(repo_root).resolve();file=root/CURRENT_POLICY_REL
    if not file.is_file() or digest(file)!=wanted:raise ValueError("CURRENT_RESEARCH_USE_POLICY_TAMPER_OR_MISSING")
    d=json.loads(file.read_text(encoding="utf8"))
    if d.get("schema")!="parent-current-research-use-hold-v2" or d.get("decision")!="HOLD_OLD32_TRAIN_BATCH_NO_AUTOFILTER":raise ValueError("CURRENT_RESEARCH_USE_POLICY_SCOPE_INVALID")
    if len(d.get("held_rows",[]))!=7 or len({x["sample_id"] for x in d["held_rows"]})!=7:raise ValueError("CURRENT_POLICY_EXPECTS_EXACT7_HOLDS")
    verify_current_loader_implementations(root,d)
    for rel,h in d["cheap_binding_evidence"].items():
        p=(root/rel).resolve()
        if not p.is_relative_to(root) or not p.is_file() or digest(p)!=h:raise ValueError("CURRENT_POLICY_GRAPH_BINDING_CHANGED")
    return d,wanted

def enforce_current_use(repo_root,*,split,purpose,current_policy_sha256=None):
    d,h=current_use_policy(repo_root,current_policy_sha256=current_policy_sha256)
    if split=="train":
        raise CurrentResearchUseHeld("CURRENT_RESEARCH_USE_HOLD_ENTIRE_TRAIN32: "+json.dumps({"held_sample_ids":[x["sample_id"] for x in d["held_rows"]],"policy_sha256":h,"automatic_filter_to25":False,"historical_training_preserved":True},sort_keys=True))
    permitted={"val":"development_validation","validation":"development_validation","synthetic_eval":"research_synthetic_fixed_reference_evaluation"}
    if permitted.get(split)!=purpose:raise ValueError("CURRENT_POLICY_DOES_NOT_AUTHORIZE_ROLE_OR_PURPOSE")
    return {"current_policy_sha256":h,"training32_currently_held":True,"development_validation_not_independent_finaltest":True}

def authorized_legacy_dependency_transition(repo_root,path,legacy_sha):
    root=Path(repo_root).resolve();actual=Path(path).resolve()
    if not actual.is_relative_to(root):return False
    d,h=current_use_policy(root)
    rule=d["legacy_code_transition"].get(actual.relative_to(root).as_posix())
    if not rule or rule["legacy_expected_sha256"]!=legacy_sha:return False
    archived=(root/rule["archived_source"]).resolve()
    return archived.is_relative_to(root) and archived.is_file() and digest(archived)==legacy_sha

def validate_train_row(row,allowed,condition):
    signed=allowed.get(row["sample_id"])
    if signed is None:raise ValueError("Row not in parent32 allowlist")
    key="C0_sha256" if condition=="C0" else "S7v2_C2_sha256"
    if row["image_sha256"]!=signed["image_sha256"] or row["label_sha256"]!=signed[key]:raise ValueError("Signed image or label differs")
def load_research_view(repo_root,*,acceptance_sha256,condition,split,purpose,current_policy_sha256=None):
    if condition not in ("C0","S7_C2"):raise ValueError("Unsupported condition")
    if split not in ("train","val"):raise ValueError("No test/final-evaluation access")
    required="research_training_baseline" if split=="train" else "development_validation"
    if purpose!=required:raise ValueError("Purpose does not authorize requested split; formal/test stays denied")
    policy_receipt=enforce_current_use(repo_root,split=split,purpose=purpose,current_policy_sha256=current_policy_sha256)
    root,signed,allowed=acceptance(repo_root,acceptance_sha256=acceptance_sha256)
    package=root/PACKAGE_REL
    hmap=json.loads((package/"SHA256.json").read_text(encoding="utf8"))
    for rel,h in hmap.items():
        p=(package/rel).resolve()
        if not p.is_relative_to(package.resolve()) or digest(p)!=h:raise ValueError("Existing package integrity failure")
    expected=[json.loads(s) for s in (package/"provenance/condition_rows.jsonl").read_text(encoding="utf8").splitlines() if s.strip()]
    expected=[r for r in expected if r["condition"]==condition and r["role"]==split]
    approved_val={r["sample_id"]:r for r in signed["_verified_audit_rows"] if r["group"]=="engineering_val16"}
    if len(approved_val)!=16:raise ValueError("Signed audit validation16 differs")
    n=32 if split=="train" else 16
    if len(expected)!=n:raise ValueError("Frozen original split denominator differs")
    os.environ.update(HF_HUB_OFFLINE="1",HF_DATASETS_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import datasets
    dictionary=datasets.load_from_disk(str(package/"datasets"/condition))
    if list(dictionary)!=["train","val"]:raise ValueError("Split roles changed")
    view=dictionary[split]
    if len(view)!=n:raise ValueError("Actual split denominator differs")
    raw=view.cast_column("image",datasets.Image(decode=False))
    checked=[]
    for i,ref in enumerate(expected):
        row=raw[i];blob=row["image"].get("bytes")
        if not blob:raise ValueError("Expected embedded original image bytes")
        ih=hashlib.sha256(blob).hexdigest();lh=hashlib.sha256(row["transcription"].encode("utf8")).hexdigest()
        if row["sample_id"]!=ref["sample_id"] or ih!=ref["image_sha256"] or lh!=ref["label_sha256"]:raise ValueError("Dataset identity/order/image/label changed")
        if row["training_eligible"] is not False or row["evaluation_eligible"] is not False:raise ValueError("Original global flags unexpectedly changed")
        value={"sample_id":row["sample_id"],"image_sha256":ih,"label_sha256":lh}
        if split=="train":validate_train_row(value,allowed,condition)
        else:
            vr=approved_val.get(row["sample_id"]);key="C0_sha256" if condition=="C0" else "S7v2_C2_sha256"
            if row["sample_id"] in allowed or vr is None or ih!=vr["image_sha256"] or lh!=vr[key]:raise ValueError("Validation differs from signed audit16")
        checked.append(value)
    if split=="train" and {r["sample_id"] for r in checked}!=set(allowed):raise ValueError("Allowlist not exact")
    if split=="val" and {r["sample_id"] for r in checked}!=set(approved_val):raise ValueError("Validation16 not exact")
    receipt={"purpose":purpose,"condition":condition,"split":split,"rows":n,"parent_acceptance_sha256":acceptance_sha256,"allowlist_exact":split=="train","research_training_data_accepted":split=="train","validation_training_authorized":False,"final_test_authorized":False,"source_PDF_silver_certified":False,"model_or_formal_training_launch_authorized":False,"legacy_global_flags_unchanged":True,"actual_rows":checked}
    receipt.update(policy_receipt)
    return view,receipt
def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument("--repo-root",required=True);p.add_argument("--acceptance-sha",required=True);p.add_argument("--condition",required=True);p.add_argument("--split",required=True);p.add_argument("--purpose",required=True);p.add_argument("--output",required=True)
    p.add_argument("--current-policy-sha")
    a=p.parse_args();out=Path(a.output)
    if out.exists():raise ValueError("Refuse output overwrite")
    # CLI is intentionally offline. API returns existing local Dataset, never model assets.
    import socket
    def blocked(*args,**kwargs):raise RuntimeError("Network disabled for data access CLI")
    socket.create_connection=blocked;socket.socket.connect=blocked;socket.getaddrinfo=blocked
    _,receipt=load_research_view(a.repo_root,acceptance_sha256=a.acceptance_sha,condition=a.condition,split=a.split,purpose=a.purpose,current_policy_sha256=a.current_policy_sha)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps({"rows":receipt["rows"],"split":a.split,"condition":a.condition,"purpose":a.purpose,"model_loaded":False}))
if __name__=="__main__":main()
