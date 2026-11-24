"""Plan fixed-label-condition experiments; never starts or authorizes training."""
import argparse,json,hashlib,re
from dataclasses import dataclass
from pathlib import Path
from omr_agent.data.pdmx_bundle import asset
CONDITIONS=("C0","C1","C2")
OFFICIAL_ENTRYPOINTS={
 "repository":"https://github.com/guang-yng/legato",
 "training":"https://github.com/guang-yng/legato/blob/main/scripts/train.py",
 "launcher":"https://github.com/guang-yng/legato/blob/main/scripts/train_legato.sh",
 "processor":"https://github.com/guang-yng/legato/blob/main/legato/models/processing_legato.py",
 "encoder_config":"https://github.com/guang-yng/legato/blob/main/legato/models/configuration_legato.py"}
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def hash_string(s):return isinstance(s,str) and bool(re.fullmatch(r"[0-9a-f]{64}",s))
@dataclass(frozen=True)
class TrainingContrastPlan:
    payload:dict
    def to_dict(self):return self.payload
def build_training_contrast_plan(conditions,contract,*,purpose="formal_label_contrast"):
    if purpose not in ("formal_label_contrast","development_io","optimizer_smoke"):raise ValueError("Unknown purpose")
    if set(conditions)!=set(CONDITIONS):raise ValueError("Exactly C0/C1/C2 conditions required")
    if contract.get("condition_overrides"):raise ValueError("Per-condition seed/steps/tokenizer/init overrides forbidden")
    indexed={}
    for name,rows in conditions.items():
        if not rows:raise ValueError("Empty condition")
        mapping={}
        for r in rows:
            sid=r.get("sample_id")
            if not isinstance(sid,str) or not sid or sid in mapping:raise ValueError("Missing/duplicate sample ID")
            if r.get("split") not in ("train","observed_development_train_candidate","observed_development") or r.get("official_split","train")!="train":raise ValueError("Training condition contains wrong split")
            if not hash_string(r.get("image_sha256")) or not hash_string(r.get("label_sha256")):raise ValueError("Actual image/label SHA required")
            mapping[sid]=r
        indexed[name]=mapping
    ids=set(indexed["C0"])
    if any(set(x)!=ids for x in indexed.values()):raise ValueError("Condition sample IDs differ")
    for sid in ids:
        if len({indexed[c][sid]["image_sha256"] for c in CONDITIONS})!=1:raise ValueError("Condition images differ for same sample ID")
    pairs={}
    for a,b in (("C0","C1"),("C1","C2"),("C0","C2")):
        changed=sorted(sid for sid in ids if indexed[a][sid]["label_sha256"]!=indexed[b][sid]["label_sha256"])
        pairs[a+"_"+b]=dict(compared=len(ids),changed=len(changed),changed_sample_ids=changed)
    no_contrast=all(p["changed"]==0 for p in pairs.values())
    blockers=[]
    def block(code,detail):blockers.append(dict(code=code,detail=detail))
    if no_contrast:block("NO_CONDITION_CONTRAST","All C0/C1/C2 label bytes are identical for all fixed images; repeating training cannot estimate a label-condition effect.")
    if type(contract.get("seed")) is not int:block("SEED_NOT_FROZEN","Explicit integer common seed required.")
    if type(contract.get("max_steps")) is not int or contract.get("max_steps",0)<=0:block("STEPS_NOT_FROZEN","Common optimizer step budget required; do not replace it with per-condition epochs.")
    if type(contract.get("effective_batch_size")) is not int or contract.get("effective_batch_size",0)<=0:block("BATCH_BUDGET_NOT_FROZEN","Common effective image batch size required.")
    for name in ("tokenizer","initialization"):
        spec=contract.get(name,{})
        if not spec.get("id"):block(name.upper()+"_ID_MISSING","Fixed "+name+" identity required.")
        if not hash_string(spec.get("sha256")):block(name.upper()+"_SHA_NOT_FROZEN","Freeze actual "+name+" asset/state SHA.")
        if spec.get("cache_verified") is not True:block(name.upper()+"_CACHE_UNVERIFIED","Verify exact local/server "+name+" assets.")
    model=contract.get("model",{})
    if model.get("family")!="legato":block("MODEL_FAMILY_UNCONFIRMED","Plan targets confirmed mature Legato ABC training entry.")
    if model.get("source_present") is not True or not re.fullmatch(r"[0-9a-f]{40}",str(model.get("code_commit",""))):block("LEGATO_SOURCE_UNPINNED_OR_ABSENT","Obtain verified official source snapshot at fixed full commit; no download is performed here.")
    enc=contract.get("encoder",{})
    if not enc.get("id") or not re.fullmatch(r"[0-9a-f]{40}",str(enc.get("revision",""))):block("ENCODER_REVISION_NOT_FROZEN","Freeze the official configuration encoder reference/revision.")
    if enc.get("permission_confirmed") is not True:block("ENCODER_ACCESS_NOT_CONFIRMED","Model weight terms/access must be verified separately from PDMX dataset permission.")
    if enc.get("cache_verified") is not True:block("ENCODER_CACHE_UNVERIFIED","Fixed encoder checkpoint must be available and checked; do not auto-download.")
    if contract.get("runtime_verified") is not True:block("TRAINING_RUNTIME_UNVERIFIED","Inference-only copista environment is not a verified Legato training runtime.")
    if not hash_string(contract.get("image_preprocessing_sha256")):block("IMAGE_PREPROCESSING_NOT_FROZEN","Same image preprocessing/tiles/augmentation policy required for every condition.")
    if contract.get("allow_truncation") is not False:block("SILENT_TRUNCATION_FORBIDDEN","Explicitly reject over-limit inputs; official collator truncation must not silently remove condition-dependent content.")
    audit=contract.get("token_length_audit",{})
    max_tokens=contract.get("max_target_tokens")
    if type(max_tokens) is not int or max_tokens<=0:block("TOKEN_LIMIT_NOT_FROZEN","Common target length budget required.")
    if not (audit.get("complete") is True and set(audit.get("conditions",[]))==set(CONDITIONS) and audit.get("tokenizer_sha256")==contract.get("tokenizer",{}).get("sha256") and audit.get("truncated_samples")==0 and audit.get("oov_count")==0):
        block("TOKEN_LENGTH_AUDIT_MISSING","Audit every condition with fixed actual tokenizer, preserve excluded denominator and prevent silent truncation.")
    elif type(max_tokens) is int and audit.get("max_observed_tokens",max_tokens+1)>max_tokens:
        block("OVER_LIMIT_LABELS","At least one target exceeds the common frozen budget.")
    vals=contract.get("validation_samples",[])
    train_rows=list(indexed["C0"].values())
    if not vals:block("INDEPENDENT_VAL_MISSING","Legato entry preprocesses validation even when evaluation is disabled; do not duplicate training data into val.")
    else:
        val_ids=set();train_images={r["image_sha256"] for r in train_rows}
        train_components={r.get("component_id") for r in train_rows}
        for r in vals:
            sid=r.get("sample_id")
            if not sid or sid in val_ids:raise ValueError("Missing/duplicate validation ID")
            val_ids.add(sid)
            if r.get("split")!="val":raise ValueError("Validation sample has wrong split")
            if sid in ids:raise ValueError("Validation sample ID overlaps training")
            if r.get("image_sha256") in train_images:raise ValueError("Validation image overlaps training")
            if r.get("component_id") and r["component_id"] in train_components:raise ValueError("Validation work component overlaps training")
        if None in train_components or any(not r.get("component_id") for r in vals):block("WORK_COMPONENT_IDENTITY_UNVERIFIED","Independent works/near-duplicate component evidence is incomplete.")
        if any(r.get("evaluation_eligible") is not True for r in vals):block("VAL_NOT_FORMALLY_CLEARED","Validation metadata does not grant formal evaluation clearance.")
    if any(r.get("training_eligible") is not True for r in train_rows):block("TRAINING_DATA_NOT_FORMALLY_CLEARED","Development input/optimizer smoke cannot grant formal training qualification.")
    status="NO_CONDITION_CONTRAST" if no_contrast else ("BLOCKED" if blockers else "DRY_RUN_CONTRAST_PLAN_READY")
    return TrainingContrastPlan(dict(schema="paper-d-training-contrast-plan-v1",status=status,purpose=purpose,samples_per_condition=len(ids),conditions=list(CONDITIONS),condition_contrast=pairs,blockers=blockers,
      fixed_contract=contract,official_entrypoints=OFFICIAL_ENTRYPOINTS,formal_contrast_ready=not blockers and purpose=="formal_label_contrast",
      development_io_structurally_valid=True,optimizer_smoke_requested=purpose=="optimizer_smoke",training_authorized=False,training_executed=False,training_eligible=False,evaluation_eligible=False,
      limits=["Plan validation does not run a model, optimizer, download or dependency installation","Same labels can support IO smoke but not label-condition effect evidence","Byte contrast alone does not prove musical correctness or meaningful normalization","No formal experiment may launch while blockers remain"]))
def load_official32_conditions(root,*,profile):
    root=Path(root).resolve()
    hashes=json.loads(asset(root,"SHA256.json").read_text(encoding="utf-8"))
    for rel,value in hashes.items():
        if digest(asset(root,rel))!=value:raise ValueError("Bundle asset checksum mismatch")
    rows=[json.loads(s) for s in asset(root,"manifest.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    conditions={c:[] for c in CONDITIONS}
    for row in rows:
        if profile not in row.get("profiles",{}):raise ValueError("Unknown profile")
        image=asset(root,row["image"]);actual=digest(image)
        if actual!=row.get("image_sha256"):raise ValueError("Image SHA differs from row")
        for c in CONDITIONS:
            label=asset(root,row["profiles"][profile][c])
            conditions[c].append(dict(sample_id=row["sample_id"],image_sha256=actual,label_sha256=digest(label),image=str(image),label=str(label),split=row["split"],official_split=row["official_split"],component_id=None,
                training_eligible=row["training_eligible"],evaluation_eligible=row["evaluation_eligible"]))
    return conditions
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("root",type=Path);p.add_argument("--profile",required=True);p.add_argument("--contract",type=Path,required=True);p.add_argument("--purpose",default="formal_label_contrast");p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise ValueError("Output exists")
    contract=json.loads(a.contract.read_text(encoding="utf-8"));conditions=load_official32_conditions(a.root,profile=a.profile)
    plan=build_training_contrast_plan(conditions,contract,purpose=a.purpose).to_dict()
    plan["input_receipt"]=dict(root=str(a.root.resolve()),profile=a.profile,manifest_sha256=digest(a.root/"manifest.jsonl"),contract_sha256=digest(a.contract))
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(dict(status=plan["status"],samples=plan["samples_per_condition"],blockers=[x["code"] for x in plan["blockers"]],training_executed=False)))
if __name__=="__main__":main()
