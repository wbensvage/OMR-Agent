"""Offline same-image S7 development DatasetDict adapter; train only, no trainer."""
import argparse,hashlib,io,json
from pathlib import Path,PurePosixPath
from PIL import Image
CONDITIONS=("C0","S7_C2")
def digest(data):return hashlib.sha256(data).hexdigest()
def asset(root,rel):
    if not isinstance(rel,str) or not rel:raise ValueError("Missing asset")
    p=PurePosixPath(rel.replace("\\\\","/"));root=Path(root).resolve()
    if p.is_absolute() or ".." in p.parts or ":" in rel:raise ValueError("Unsafe asset")
    out=(root/rel).resolve()
    if not out.is_relative_to(root) or not out.is_file():raise ValueError("Missing/escaping asset")
    return out
def load_condition_rows(root,*,purpose="development_dataset_io",expected_samples=None,source_components=None):
    if purpose!="development_dataset_io":raise ValueError("Development dataset IO only; no formal training/evaluation")
    root=Path(root).resolve();hashes=json.loads(asset(root,"SHA256.json").read_text(encoding="utf-8"))
    for rel,want in hashes.items():
        if digest(asset(root,rel).read_bytes())!=want:raise ValueError("Asset checksum mismatch")
    rows=[json.loads(s) for s in asset(root,"manifest.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    if not rows or (expected_samples is not None and len(rows)!=expected_samples):raise ValueError("Denominator mismatch")
    ids=[];views={c:[] for c in CONDITIONS};common=[]
    for row in rows:
        sid=row.get("sample_id")
        if not isinstance(sid,str) or not sid or sid in ids:raise ValueError("Missing/duplicate sample ID")
        ids.append(sid)
        if row.get("training_eligible") is not False or row.get("evaluation_eligible") is not False:raise ValueError("Development input claims formal qualification")
        if row.get("official_split")!="train":raise ValueError("Only already-developed official train inputs allowed")
        image=asset(root,row["image"]);blob=image.read_bytes()
        if digest(blob)!=row.get("image_sha256"):raise ValueError("Image SHA mismatch")
        with Image.open(io.BytesIO(blob)) as im:im.load();width,height=im.size
        labels={c:asset(root,row[c]).read_bytes() for c in CONDITIONS}
        for c,b in labels.items():
            if digest(b)!=row.get(c+"_sha256"):raise ValueError("Label SHA mismatch")
            if not b.strip():raise ValueError("Empty label")
        changed=labels["C0"]!=labels["S7_C2"]
        if type(row.get("accepted_changed")) is not bool:raise ValueError("Explicit accepted-change boolean required")
        if not row["accepted_changed"] and changed:raise ValueError("Held/unchanged sample must keep raw C0")
        if row["accepted_changed"] and (not changed or row.get("explicit_interval_contract_passed") is not True):raise ValueError("Accepted change lacks exact interval contract")
        meta=(source_components or {}).get(row["filename"],{})
        components=meta.get("candidate_components",[])
        if not isinstance(components,list) or not all(isinstance(x,str) for x in components):raise ValueError("Invalid component metadata")
        component=json.dumps(sorted(set(components)),separators=(",",":"))
        common.append(dict(sample_id=sid,filename=row["filename"],image_sha256=digest(blob),width=width,height=height,accepted_changed=changed,source_component=component,source_component_status="candidate_only_not_certified" if components else "unresolved_source_identity"))
        for c in CONDITIONS:
            views[c].append(dict(sample_id=sid,filename=row["filename"],condition=c,image=str(image),image_sha256=digest(blob),transcription=labels[c].decode("utf-8"),label_sha256=digest(labels[c]),source_component=component,source_component_status=common[-1]["source_component_status"],training_eligible=False,evaluation_eligible=False))
    return views,common
def validate_independent_validation(train_rows,validation_rows):
    ids={r["sample_id"] for r in train_rows};images={r["image_sha256"] for r in train_rows}
    def components(r):
        value=r.get("source_component")
        try:parsed=json.loads(value) if isinstance(value,str) else value
        except (ValueError,TypeError):parsed=[value] if value else []
        return set(parsed) if isinstance(parsed,list) else {str(parsed)} if parsed else set()
    if not validation_rows:raise ValueError("Independent validation is missing; never duplicate train as val")
    all_train=set().union(*(components(r) for r in train_rows))
    for row in validation_rows:
        if row["sample_id"] in ids:raise ValueError("Validation sample ID leaks from train")
        if row["image_sha256"] in images:raise ValueError("Validation image leaks from train")
        if components(row)&all_train:raise ValueError("Validation source component leaks from train")
    if any(r.get("source_component_status")!="verified" for r in [*train_rows,*validation_rows]):raise ValueError("Independent validation work identity remains unverified")
    return True
def export_train_only(root,output,*,expected_samples=None,source_components=None,purpose="development_dataset_io",jsonl_only=False):
    output=Path(output).resolve()
    if output.exists():raise ValueError("Output exists")
    views,common=load_condition_rows(root,purpose=purpose,expected_samples=expected_samples,source_components=source_components)
    output.mkdir(parents=True,exist_ok=False)
    ids=[r["sample_id"] for r in common]
    order_sha=digest(json.dumps(ids,separators=(",",":")).encode())
    for c,rows in views.items():
        (output/(c+"_inputs.jsonl")).write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")
    hf=dict(available=False,exported=False,load_from_disk_verified=False,views={})
    if not jsonl_only:
        try:
            import datasets,pyarrow
        except ImportError as e:
            hf["dependency_missing"]=getattr(e,"name",None)
        else:
            hf.update(available=True,datasets_version=datasets.__version__,pyarrow_version=pyarrow.__version__)
            features=datasets.Features(dict(image=datasets.Image(),transcription=datasets.Value("string"),filename=datasets.Value("string"),condition=datasets.Value("string"),source_component=datasets.Value("string"),source_component_status=datasets.Value("string"),sample_id=datasets.Value("string"),image_sha256=datasets.Value("string"),label_sha256=datasets.Value("string"),training_eligible=datasets.Value("bool"),evaluation_eligible=datasets.Value("bool")))
            for c,rows in views.items():
                examples=[]
                for row in rows:
                    x=dict(row);x["image"]={"bytes":Path(row["image"]).read_bytes(),"path":None};examples.append(x)
                ds=datasets.Dataset.from_list(examples,features=features);pack=datasets.DatasetDict({"train":ds});target=output/c
                pack.save_to_disk(str(target));loaded=datasets.load_from_disk(str(target))
                if list(loaded)!=["train"] or len(loaded["train"])!=len(rows):raise ValueError("Train-only DatasetDict roundtrip mismatch")
                raw=loaded["train"].cast_column("image",datasets.Image(decode=False))
                for i,row in enumerate(rows):
                    got=raw[i];image=got["image"];blob=image["bytes"] if image["bytes"] is not None else Path(image["path"]).read_bytes()
                    if got["sample_id"]!=row["sample_id"] or digest(blob)!=row["image_sha256"] or digest(got["transcription"].encode("utf-8"))!=row["label_sha256"]:raise ValueError("HF image/label/order roundtrip mismatch")
                    if got["training_eligible"] is not False or got["evaluation_eligible"] is not False:raise ValueError("HF view upgrades qualification")
                    with Image.open(io.BytesIO(blob)) as im:im.load()
                native=dict(ok=False,checked_rows=1)
                try:
                    im=loaded["train"][0]["image"];im.load();native.update(ok=True,dimensions=list(im.size))
                except Exception as e:native["error_type"]=type(e).__name__
                hf["views"][c]=dict(rows=len(rows),path=str(target),columns=loaded["train"].column_names,all_rows_image_label_sha_and_order_verified=True,native_image_decode=native)
            hf.update(exported=True,load_from_disk_verified=True)
    receipt=dict(samples=len(common),condition_views=list(CONDITIONS),rows_across_conditions=sum(len(r) for r in views.values()),accepted_changed=sum(r["accepted_changed"] for r in common),same_sample_order_sha256=order_sha,
      original_images_shared_and_unchanged=True,source_manifest_sha256=digest((Path(root)/"manifest.jsonl").read_bytes()),hf=hf,
      split_names=["train"] if hf["exported"] else [],val_missing=True,test_missing=True,legato_train_entry_ready=False,tokenizer_loaded=False,tokenization_performed=False,trainer_started=False,training_eligible=False,evaluation_eligible=False,
      blockers=["Independent validation is missing; official Legato entry indexes val even if do_eval is false","No tokenizer/processor/encoder assets or access qualified by this adapter","No token-length/OOV/truncation audit","No common initialization/step/batch budget or model training runtime frozen","Source identity/components are candidate metadata, not certified independence","S7 explicit interval contract is not old generic C2 or full source correctness"])
    (output/"receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"common_order_and_images.json").write_text(json.dumps(common,ensure_ascii=False,indent=2),encoding="utf-8")
    return receipt
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("root",type=Path);p.add_argument("output",type=Path);p.add_argument("--expected-samples",type=int);p.add_argument("--components",type=Path);p.add_argument("--purpose",default="development_dataset_io");p.add_argument("--jsonl-only",action="store_true")
    a=p.parse_args();components=json.loads(a.components.read_text(encoding="utf-8")) if a.components else None
    r=export_train_only(a.root,a.output,expected_samples=a.expected_samples,source_components=components,purpose=a.purpose,jsonl_only=a.jsonl_only)
    print(json.dumps(dict(samples=r["samples"],changed=r["accepted_changed"],hf_exported=r["hf"]["exported"],load_from_disk_verified=r["hf"]["load_from_disk_verified"],val_missing=True,training_started=False)))
if __name__=="__main__":main()


# Explicit parent-bound v2 engineering export. Existing v1 API remains unchanged.
def validate_v2_parent_gate(repo_root,acceptance,expected_sha,replay_root):
    repo_root=Path(repo_root).resolve();acceptance=Path(acceptance);replay_root=Path(replay_root)
    if digest(acceptance.read_bytes())!=expected_sha:raise ValueError("Parent acceptance SHA differs")
    r=json.loads(acceptance.read_text(encoding="utf-8"))
    if r.get("schema")!="s7-v2-parent-engineering-acceptance-v1" or r.get("accepted_for_engineering_export") is not True or r.get("allow_new_validation_export") is not True:raise ValueError("Parent has not accepted engineering validation export")
    if r.get("formal_training_authorized") is not False or r.get("formal_evaluation_authorized") is not False:raise ValueError("Engineering API cannot consume formal authorization")
    required={"src/omr_agent/abc/hidden_rest_spelling.py","src/omr_agent/data/pdmx_hidden_rest_profile.py"}
    if not required.issubset(r.get("implementation_sha256",{})):raise ValueError("Exact two-module v2 implementation required")
    for rel,want in r["implementation_sha256"].items():
        if digest(asset(repo_root,rel).read_bytes())!=want:raise ValueError("Current v2 implementation differs")
    for file,key in (("summary.json","evidence_summary_sha256"),("tests.log","test_log_sha256")):
        if digest((replay_root/file).read_bytes())!=r.get(key):raise ValueError("Reviewed replay evidence differs")
    if json.loads((replay_root/"summary.json").read_text(encoding="utf-8")).get("profile")!="hidden-dyadic-rest-spelling-development-v2-hardening":raise ValueError("Replay is not reviewed v2")
    return r
def verify_saved_v2_label(raw,accepted,replay):
    if digest(raw)!=replay.get("before_sha256"):raise ValueError("Replay raw C0 differs")
    changed=accepted!=raw
    if replay.get("v2_accepted_changed") is not changed:raise ValueError("Replay change flag differs")
    if changed:
        if replay.get("status")!="explicit_hidden_rest_contract_checked_development" or digest(accepted)!=replay.get("proposal_sha256"):raise ValueError("Accepted bytes not reviewed v2 proposal")
        for version in ("v238","v245"):
            r=replay.get("readers",{}).get(version,{})
            if r.get("before_ok") is not True or r.get("after_ok") is not True or r.get("contract",{}).get("ok") is not True:raise ValueError("Missing explicit dual-reader v2 contract")
    return changed
def validate_engineering_trainval_metadata(train,val,contract):
    for name,rows in (("train",train),("validation",val)):
        if len(rows)!=contract[name]["rows"] or [r["sample_id"] for r in rows]!=contract[name]["order"]:raise ValueError("Full denominator/order required; trigger-only selection forbidden")
        if len({r["sample_id"] for r in rows})!=len(rows):raise ValueError("Duplicate split IDs")
        if any(r.get("training_eligible") is not False or r.get("evaluation_eligible") is not False for r in rows):raise ValueError("Cannot upgrade formal qualification")
    for key in ("sample_id","filename","image_sha256"):
        if {r[key] for r in train}&{r[key] for r in val}:raise ValueError("Train/val "+key+" overlap")
    def comps(rows):return {c for r in rows for c in json.loads(r["source_component"])}
    if comps(train)&comps(val):raise ValueError("Candidate component overlap")
    if not all(json.loads(r["source_component"]) for r in train+val):raise ValueError("Missing component metadata")
    return dict(id_overlap=0,filename_overlap=0,image_overlap=0,candidate_component_overlap=0,identity_certified=False,validation_is_exposed_engineering_not_unseen_test=True)
def export_signed_v2_trainval(repo_root,train_root,val_root,replay_root,acceptance,acceptance_sha,split_contract,output,*,purpose="engineering_dataset_io"):
    if purpose!="engineering_dataset_io":raise ValueError("Engineering dataset IO only")
    repo_root=Path(repo_root).resolve();replay_root=Path(replay_root);output=Path(output)
    if output.exists():raise ValueError("Output exists")
    signed=validate_v2_parent_gate(repo_root,acceptance,acceptance_sha,replay_root)
    split_contract=Path(split_contract);contract=json.loads(split_contract.read_text(encoding="utf-8"))
    if contract.get("schema")!="paper-d-engineering-split-contract-v1":raise ValueError("Reviewed split contract required")
    metadata={}
    for entry in contract["inputs"]:
        p=asset(repo_root,entry["path"])
        if digest(p.read_bytes())!=entry["sha256"]:raise ValueError("Split metadata changed")
        if p.suffix==".json":metadata[p.name]=json.loads(p.read_text(encoding="utf-8"))
        else:metadata[p.name]=p
    components=metadata["source_components_candidate_only.json"]
    oldimages={r["sample_id"]:r["image_sha256"] for r in metadata["common_order_and_images.json"]}
    sourceval=Path(val_root)/"manifest.jsonl"
    if metadata["manifest.jsonl"].resolve()!=sourceval.resolve():raise ValueError("Validation source differs from reviewed contract")
    replay_rows=json.loads((replay_root/"replay_results.json").read_text(encoding="utf-8"))
    replaymap={(r["group"],r["filename"]):r for r in replay_rows}
    if len(replaymap)!=len(replay_rows):raise ValueError("Duplicate replay evidence")
    prepared={};sources={}
    for role,root,group in (("train",Path(train_root),"development32"),("val",Path(val_root),"previously_frozen16")):
        hashes=json.loads(asset(root,"SHA256.json").read_text(encoding="utf-8"))
        for rel,want in hashes.items():
            if digest(asset(root,rel).read_bytes())!=want:raise ValueError("Source bundle checksum mismatch")
        rows=[json.loads(s) for s in asset(root,"manifest.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()];out=[]
        for row in rows:
            if row.get("official_split")!="train" or row.get("training_eligible") is not False or row.get("evaluation_eligible") is not False:raise ValueError("Invalid source scope/qualification")
            image=asset(root,row["image"]);blob=image.read_bytes();raw=asset(root,row["C0"]).read_bytes()
            if digest(blob)!=row["image_sha256"] or digest(raw)!=row["C0_sha256"]:raise ValueError("Image/raw C0 checksum mismatch")
            if role=="train" and oldimages.get(row["sample_id"])!=digest(blob):raise ValueError("Train image differs from reviewed split")
            r=replaymap.get((group,row["filename"]))
            if r is None:raise ValueError("No saved exact v2 replay")
            accepted=asset(replay_root,"replay/"+group+"/"+row["filename"]+"/C2_candidate.abc").read_bytes()
            changed=verify_saved_v2_label(raw,accepted,r)
            comp=components.get(row["filename"],{}).get("candidate_components",[]) if role=="train" else row.get("near_components",[])
            with Image.open(io.BytesIO(blob)) as im:im.load()
            out.append(dict(sample_id=row["sample_id"],filename=row["filename"],image=str(image),image_sha256=digest(blob),source_component=json.dumps(sorted(set(comp)),separators=(",",":")),source_component_status="candidate_only_not_certified",C0=raw,S7_C2=accepted,accepted_changed_v2=changed,v2_status=r["status"],training_eligible=False,evaluation_eligible=False))
        prepared[role]=out;sources[role]=dict(root=str(root),manifest_sha256=digest((root/"manifest.jsonl").read_bytes()),replay_group=group)
    leakage=validate_engineering_trainval_metadata(prepared["train"],prepared["val"],contract)
    if len(replay_rows)!=len(prepared["train"])+len(prepared["val"]):raise ValueError("Replay denominator mismatch")
    import datasets,pyarrow
    output.mkdir(parents=True,exist_ok=False)
    fields={k:datasets.Value("string") for k in ("transcription","filename","condition","source_component","source_component_status","sample_id","image_sha256","label_sha256","profile_version","split_role")}
    fields.update(image=datasets.Image(),accepted_changed_v2=datasets.Value("bool"),training_eligible=datasets.Value("bool"),evaluation_eligible=datasets.Value("bool"))
    features=datasets.Features(fields);roundtrips={};manifest=[]
    for condition in CONDITIONS:
        packs={}
        for role,rows in prepared.items():
            examples=[]
            for row in rows:
                x={k:row[k] for k in ("sample_id","filename","source_component","source_component_status","image_sha256","accepted_changed_v2","training_eligible","evaluation_eligible")}
                x.update(image={"bytes":Path(row["image"]).read_bytes(),"path":None},transcription=row[condition].decode("utf-8"),label_sha256=digest(row[condition]),condition=condition,profile_version="S7v2-explicit-interval-contract",split_role="exposed_engineering_"+role)
                examples.append(x)
            packs[role]=datasets.Dataset.from_list(examples,features=features)
        target=output/condition;datasets.DatasetDict(packs).save_to_disk(str(target));loaded=datasets.load_from_disk(str(target))
        if list(loaded)!=["train","val"] or "test" in loaded:raise ValueError("Only engineering train/val allowed")
        checks={}
        for role,rows in prepared.items():
            if len(loaded[role])!=len(rows):raise ValueError("Reloaded denominator differs")
            rawds=loaded[role].cast_column("image",datasets.Image(decode=False))
            for i,row in enumerate(rows):
                got=rawds[i];image=got["image"];blob=image["bytes"] if image["bytes"] is not None else Path(image["path"]).read_bytes()
                if got["sample_id"]!=row["sample_id"] or digest(blob)!=row["image_sha256"] or digest(got["transcription"].encode("utf-8"))!=digest(row[condition]):raise ValueError("Image/label/order roundtrip differs")
                if got["training_eligible"] is not False or got["evaluation_eligible"] is not False:raise ValueError("Roundtrip formal qualification upgrade")
                with Image.open(io.BytesIO(blob)) as im:im.load()
                manifest.append(dict(condition=condition,role=role,sample_id=row["sample_id"],filename=row["filename"],image_sha256=row["image_sha256"],label_sha256=digest(row[condition]),accepted_changed_v2=row["accepted_changed_v2"],source_component=row["source_component"],training_eligible=False,evaluation_eligible=False))
            loaded[role][0]["image"].load()
            checks[role]=dict(rows=len(rows),image_label_sha_and_order_all_verified=True,native_hf_first_image_decoded=True)
        roundtrips[condition]=checks
    validate_v2_parent_gate(repo_root,acceptance,acceptance_sha,replay_root)
    receipt=dict(schema="paper-d-engineering-s7v2-trainval-dataset-v1",parent_acceptance_sha256=acceptance_sha,split_contract_sha256=digest(split_contract.read_bytes()),replay_results_sha256=digest((replay_root/"replay_results.json").read_bytes()),implementation_sha256=signed["implementation_sha256"],source_receipts=sources,condition_views=list(CONDITIONS),split_rows={k:len(v) for k,v in prepared.items()},accepted_changes_v2={k:sum(r["accepted_changed_v2"] for r in v) for k,v in prepared.items()},roundtrips=roundtrips,actual_rows_verified=len(manifest),leakage=leakage,datasets_version=datasets.__version__,pyarrow_version=pyarrow.__version__,val_missing=False,test_missing=True,validation_purpose="Full16 exposed engineering validation, not unseen final test",S7_reexecuted=False,tokenizer_loaded=False,trainer_started=False,training_entry_ready=False,training_eligible=False,evaluation_eligible=False,remaining_blockers=["Model permissions/cache/runtime","Actual tokenizer length/OOV/no-truncation audit","Common init/steps/batch/seed freeze","Candidate component isolation and release permission","Final independently untouched test"])
    (output/"manifest.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in manifest),encoding="utf-8")
    (output/"receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf-8")
    return receipt
