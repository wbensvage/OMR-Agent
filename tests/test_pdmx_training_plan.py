import copy,pytest
from omr_agent.data.pdmx_training_plan import build_training_contrast_plan
def rows(contrast=False):
 d={}
 for c in ("C0","C1","C2"):
  d[c]=[dict(sample_id="s",image_sha256="a"*64,label_sha256=("c" if contrast and c=="C2" else "b")*64,split="train",official_split="train",component_id="work1",training_eligible=True,evaluation_eligible=False)]
 return d
def contract():
 return dict(seed=1,max_steps=100,effective_batch_size=2,tokenizer=dict(id="fixed-tokenizer",sha256="1"*64,cache_verified=True),initialization=dict(id="common-init",sha256="2"*64,cache_verified=True),model=dict(family="legato",source_present=True,code_commit="3"*40),encoder=dict(id="fixed-encoder",revision="4"*40,permission_confirmed=True,cache_verified=True),runtime_verified=True,image_preprocessing_sha256="5"*64,allow_truncation=False,max_target_tokens=1024,token_length_audit=dict(complete=True,conditions=["C0","C1","C2"],tokenizer_sha256="1"*64,truncated_samples=0,oov_count=0,max_observed_tokens=100),validation_samples=[dict(sample_id="v",image_sha256="d"*64,split="val",component_id="work2",evaluation_eligible=True)])
def test_identical_labels_refuse_formal_contrast():
 p=build_training_contrast_plan(rows(),contract()).to_dict()
 assert p["status"]=="NO_CONDITION_CONTRAST" and not p["formal_contrast_ready"] and not p["training_authorized"]
def test_changed_labels_only_make_dry_run_ready_never_launch():
 p=build_training_contrast_plan(rows(True),contract()).to_dict()
 assert p["status"]=="DRY_RUN_CONTRAST_PLAN_READY" and p["condition_contrast"]["C0_C2"]["changed"]==1
 assert not p["training_executed"] and not p["training_eligible"]
def test_different_image_for_same_id_refused():
 r=rows(True);r["C2"][0]["image_sha256"]="f"*64
 with pytest.raises(ValueError,match="images differ"):build_training_contrast_plan(r,contract())
def test_condition_id_set_mismatch_refused():
 r=rows(True);r["C2"][0]["sample_id"]="other"
 with pytest.raises(ValueError,match="IDs differ"):build_training_contrast_plan(r,contract())
def test_official_test_split_cannot_be_training_condition():
 r=rows(True);r["C0"][0]["official_split"]="test"
 with pytest.raises(ValueError,match="wrong split"):build_training_contrast_plan(r,contract())
def test_validation_work_overlap_refused():
 c=contract();c["validation_samples"][0]["component_id"]="work1"
 with pytest.raises(ValueError,match="work component overlaps"):build_training_contrast_plan(rows(True),c)
def test_missing_tokenizer_explicit_blocker():
 c=contract();c.pop("tokenizer")
 p=build_training_contrast_plan(rows(True),c).to_dict()
 assert "TOKENIZER_ID_MISSING" in {x["code"] for x in p["blockers"]} and not p["formal_contrast_ready"]
def test_silent_truncation_cannot_be_enabled():
 c=contract();c["allow_truncation"]=True
 assert "SILENT_TRUNCATION_FORBIDDEN" in {x["code"] for x in build_training_contrast_plan(rows(True),c).to_dict()["blockers"]}
def test_optimizer_smoke_never_upgrades_development_data():
 r=rows(True)
 for items in r.values():items[0]["training_eligible"]=False
 p=build_training_contrast_plan(r,contract(),purpose="optimizer_smoke").to_dict()
 assert not p["formal_contrast_ready"] and not p["training_authorized"] and "TRAINING_DATA_NOT_FORMALLY_CLEARED" in {x["code"] for x in p["blockers"]}
def test_per_condition_budget_override_forbidden():
 c=contract();c["condition_overrides"]={"C2":{"max_steps":200}}
 with pytest.raises(ValueError,match="overrides forbidden"):build_training_contrast_plan(rows(True),c)
