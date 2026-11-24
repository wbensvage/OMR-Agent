import hashlib,json,pytest
from PIL import Image
from omr_agent.data.pdmx_legato_dataset_adapter import load_condition_rows,export_train_only,validate_independent_validation
def refresh(p,rows):
 (p/"manifest.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
 h={f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob("*") if f.is_file() and f.name!="SHA256.json"}
 (p/"SHA256.json").write_text(json.dumps(h))
def fixture(p):
 rows=[]
 for sid,change in (("a",True),("b",False)):
  d=p/sid;d.mkdir();Image.new("RGB",(4,6),"white").save(d/"image.png")
  for c in ("C0","S7_C2"):(d/(c+".abc")).write_text("X:1\nK:C\n"+("x4 x" if change and c=="S7_C2" else "x5")+"|\n")
  rows.append(dict(sample_id=sid,filename=sid,official_split="train",image=sid+"/image.png",image_sha256=hashlib.sha256((d/"image.png").read_bytes()).hexdigest(),C0=sid+"/C0.abc",S7_C2=sid+"/S7_C2.abc",C0_sha256=hashlib.sha256((d/"C0.abc").read_bytes()).hexdigest(),S7_C2_sha256=hashlib.sha256((d/"S7_C2.abc").read_bytes()).hexdigest(),accepted_changed=change,explicit_interval_contract_passed=True if change else None,training_eligible=False,evaluation_eligible=False))
 refresh(p,rows);return rows
def test_common_ids_images_and_real_condition_difference(tmp_path):
 fixture(tmp_path);views,common=load_condition_rows(tmp_path,expected_samples=2)
 assert [r["sample_id"] for r in views["C0"]]==[r["sample_id"] for r in views["S7_C2"]]
 assert [r["image_sha256"] for r in views["C0"]]==[r["image_sha256"] for r in views["S7_C2"]]
 assert sum(r["accepted_changed"] for r in common)==1
def test_image_tampering_rejected(tmp_path):
 fixture(tmp_path);(tmp_path/"a/image.png").write_bytes(b"bad")
 with pytest.raises(ValueError,match="checksum"):load_condition_rows(tmp_path)
def test_duplicate_ids_rejected(tmp_path):
 rows=fixture(tmp_path);rows[1]["sample_id"]="a";refresh(tmp_path,rows)
 with pytest.raises(ValueError,match="duplicate"):load_condition_rows(tmp_path)
def test_held_candidate_cannot_leak_into_condition(tmp_path):
 rows=fixture(tmp_path);rows[0]["accepted_changed"]=False;refresh(tmp_path,rows)
 with pytest.raises(ValueError,match="keep raw C0"):load_condition_rows(tmp_path)
def test_no_formal_training_purpose(tmp_path):
 with pytest.raises(ValueError,match="Development dataset IO"):load_condition_rows(tmp_path,purpose="training")
def test_val_id_or_image_leak_rejected():
 train=[dict(sample_id="a",image_sha256="x",source_component='["w1"]',source_component_status="verified")]
 with pytest.raises(ValueError,match="sample ID leaks"):validate_independent_validation(train,train)
 with pytest.raises(ValueError,match="image leaks"):validate_independent_validation(train,[dict(sample_id="v",image_sha256="x",source_component='["w2"]',source_component_status="verified")])
def test_unknown_component_not_independent_val():
 train=[dict(sample_id="a",image_sha256="x",source_component="[]",source_component_status="unresolved_source_identity")]
 with pytest.raises(ValueError,match="identity remains unverified"):validate_independent_validation(train,[dict(sample_id="v",image_sha256="y",source_component='["w2"]',source_component_status="verified")])
def test_actual_hf_roundtrip_train_only(tmp_path):
 pytest.importorskip("datasets");p=tmp_path/"source";p.mkdir();fixture(p)
 r=export_train_only(p,tmp_path/"out",expected_samples=2)
 assert r["hf"]["load_from_disk_verified"] and r["split_names"]==["train"] and r["val_missing"]
 assert not r["legato_train_entry_ready"] and not r["trainer_started"]
def test_denominator_and_path_escape_preserved(tmp_path):
 rows=fixture(tmp_path)
 with pytest.raises(ValueError,match="Denominator"):load_condition_rows(tmp_path,expected_samples=3)
 rows[0]["image"]="../outside.png";refresh(tmp_path,rows)
 with pytest.raises(ValueError,match="Unsafe"):load_condition_rows(tmp_path)


from omr_agent.data.pdmx_legato_dataset_adapter import validate_v2_parent_gate,verify_saved_v2_label,validate_engineering_trainval_metadata
def signed_fixture(p):
 repo=p/"repo";replay=p/"replay";repo.mkdir();replay.mkdir();pinned={}
 for rel in ("src/omr_agent/abc/hidden_rest_spelling.py","src/omr_agent/data/pdmx_hidden_rest_profile.py"):
  f=repo/rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"v2");pinned[rel]=hashlib.sha256(b"v2").hexdigest()
 (replay/"summary.json").write_text(json.dumps(dict(profile="hidden-dyadic-rest-spelling-development-v2-hardening")));(replay/"tests.log").write_text("reviewed tests")
 r=dict(schema="s7-v2-parent-engineering-acceptance-v1",accepted_for_engineering_export=True,allow_new_validation_export=True,formal_training_authorized=False,formal_evaluation_authorized=False,implementation_sha256=pinned,evidence_summary_sha256=hashlib.sha256((replay/"summary.json").read_bytes()).hexdigest(),test_log_sha256=hashlib.sha256((replay/"tests.log").read_bytes()).hexdigest())
 file=p/"acceptance.json";file.write_text(json.dumps(r));return repo,replay,file,r
def test_parent_export_gate_requires_exact_receipt_sha(tmp_path):
 repo,replay,file,r=signed_fixture(tmp_path)
 with pytest.raises(ValueError,match="acceptance SHA"):validate_v2_parent_gate(repo,file,"0"*64,replay)
def test_parent_export_rejects_changed_implementation(tmp_path):
 repo,replay,file,r=signed_fixture(tmp_path);(repo/"src/omr_agent/abc/hidden_rest_spelling.py").write_bytes(b"v3")
 with pytest.raises(ValueError,match="implementation differs"):validate_v2_parent_gate(repo,file,hashlib.sha256(file.read_bytes()).hexdigest(),replay)
def test_no_new_val_without_parent_acceptance(tmp_path):
 repo,replay,file,r=signed_fixture(tmp_path);r["allow_new_validation_export"]=False;file.write_text(json.dumps(r))
 with pytest.raises(ValueError,match="not accepted"):validate_v2_parent_gate(repo,file,hashlib.sha256(file.read_bytes()).hexdigest(),replay)
def test_v2_accepted_bytes_are_exact_reviewed_proposal():
 raw=b"x5";good=b"x4 x";r=dict(before_sha256=hashlib.sha256(raw).hexdigest(),proposal_sha256=hashlib.sha256(good).hexdigest(),v2_accepted_changed=True,status="explicit_hidden_rest_contract_checked_development",readers={v:dict(before_ok=True,after_ok=True,contract=dict(ok=True)) for v in ("v238","v245")})
 assert verify_saved_v2_label(raw,good,r)
 with pytest.raises(ValueError,match="not reviewed v2"):verify_saved_v2_label(raw,b"x3 x2",r)
def test_held_cannot_reuse_changed_v1_bytes():
 raw=b"x5";r=dict(before_sha256=hashlib.sha256(raw).hexdigest(),v2_accepted_changed=False,status="held_hidden_rest_contract")
 assert not verify_saved_v2_label(raw,raw,r)
 with pytest.raises(ValueError,match="flag differs"):verify_saved_v2_label(raw,b"x4 x",r)
def split_rows():
 t=[dict(sample_id="t",filename="1",image_sha256="a",source_component='["tc"]',training_eligible=False,evaluation_eligible=False)]
 v=[dict(sample_id="v",filename="2",image_sha256="b",source_component='["vc"]',training_eligible=False,evaluation_eligible=False),dict(sample_id="v2",filename="3",image_sha256="c",source_component='["vc2"]',training_eligible=False,evaluation_eligible=False)]
 return t,v,dict(train=dict(rows=1,order=["t"]),validation=dict(rows=2,order=["v","v2"]))
def test_keep_all_val_not_only_trigger_rows():
 t,v,c=split_rows();assert validate_engineering_trainval_metadata(t,v,c)["validation_is_exposed_engineering_not_unseen_test"]
 with pytest.raises(ValueError,match="trigger-only"):validate_engineering_trainval_metadata(t,v[:1],c)
def test_engineering_split_rejects_image_and_component_leakage():
 t,v,c=split_rows();v[0]["image_sha256"]="a"
 with pytest.raises(ValueError,match="image_sha256 overlap"):validate_engineering_trainval_metadata(t,v,c)
 t,v,c=split_rows();v[0]["source_component"]='["tc"]'
 with pytest.raises(ValueError,match="component overlap"):validate_engineering_trainval_metadata(t,v,c)
def test_engineering_export_cannot_upgrade_flags():
 t,v,c=split_rows();v[0]["evaluation_eligible"]=True
 with pytest.raises(ValueError,match="upgrade formal"):validate_engineering_trainval_metadata(t,v,c)
