import hashlib,types
import pytest
import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location("local_legato_token_audit",Path(__file__).resolve().parents[1]/"scripts/pdmx_legato_token_audit_20261121.py")
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
audit_example,budgets,validate_views,local_asset_gate=(module.audit_example,module.budgets,module.validate_views,module.local_asset_gate)
class FakeProcessor:
 """Only synthetic IDs; no real tokenizer, image encoder or statistical evidence."""
 def __init__(self,n=4,limit=8,image_mask=True):
  self.n=n;self.calls=[];self.image_token_id=9
  self.tokenizer=types.SimpleNamespace(model_max_length=limit,additional_special_tokens_ids=[9] if image_mask else [],pad_token_id=0,bos_token_id=1,eos_token_id=2)
 def __call__(self,**kw):
  self.calls.append(kw);assert kw["truncation"] is False
  if "num_tiles" in kw:return {"input_ids":[[1,9,1]]}
  if "images" not in kw:return {"input_ids":[[3,4]]}
  ids=[9,1]+[3]*(self.n-2);tiles=[[1]]
  if kw["padding"]=="max_length":
   return {"input_ids":[ids+[0]*(self.tokenizer.model_max_length-len(ids))],"attention_mask":[[1]*len(ids)+[0]*(self.tokenizer.model_max_length-len(ids))],"num_tiles":tiles}
  return {"input_ids":[ids],"num_tiles":tiles}
def row():return dict(sample_id="one",condition="C0",role="train",image=object(),transcription="C")
def cfg(n=16):return {"text_config":{"max_position_embeddings":n}}
def test_joint_mask_exact_budget():
 p=FakeProcessor(n=8);r=audit_example(p,cfg(),row())
 assert r["status"]=="measured_untruncated" and r["supervised_label_tokens"]==7
 assert "images" in p.calls[0] and "text" in p.calls[0] and "num_tiles" in p.calls[1]
def test_long_denominator_retained_not_truncated():
 p=FakeProcessor(n=9);r=audit_example(p,cfg(),row())
 assert r["status"]=="held" and r["reason"]=="OVER_LENGTH_NO_TRUNCATION_ALLOWED"
 assert r["untruncated_joint_tokens"]==9 and len(p.calls)==1 and not r["truncated"]
def test_unknown_budget_no_processor_call():
 p=FakeProcessor(limit=10**30);r=audit_example(p,cfg(),row())
 assert r["status"]=="held" and "UNKNOWN" in r["reason"] and not p.calls
def test_missing_model_budget_held():
 with pytest.raises(ValueError,match="UNKNOWN"):budgets(FakeProcessor().tokenizer,{})
def test_model_smaller_than_padding_held():
 with pytest.raises(ValueError,match="PADDING_EXCEEDS"):budgets(FakeProcessor().tokenizer,cfg(4))
def test_image_token_mask_required():
 p=FakeProcessor(image_mask=False);r=audit_example(p,cfg(),row())
 assert r["status"]=="held" and "IMAGE_TOKEN_NOT_MASKED" in r["reason"] and not p.calls
def test_pad_mask_keeps_upstream_bos_policy():
 r=audit_example(FakeProcessor(),cfg(),row())
 assert r["masked_label_tokens"]==5 and not r["bos_is_masked"]
 assert r["exact_torch_mask_replayed"] is False
def views():
 binary=b"image";s=hashlib.sha256(binary).hexdigest()
 return {c:[dict(sample_id=role,image_sha256=s,image_bytes=binary,role=role) for role in ("train","val")] for c in ("C0","S7_C2")}
def test_paired_order_refused():
 v=views();v["S7_C2"][0]["sample_id"]="wrong"
 with pytest.raises(ValueError,match="order"):validate_views(v)
def test_paired_image_sha_refused():
 v=views();v["S7_C2"][0]["image_bytes"]=b"changed"
 with pytest.raises(ValueError,match="Actual image"):validate_views(v)
def test_missing_assets_blocks_before_any_data_or_processor(tmp_path):
 r=local_asset_gate(tmp_path,None)
 assert r["status"]=="BLOCKED_BEFORE_DATA_PROCESSOR" and not r["data_loaded"] and not r["processor_loaded"] and r["actual96_token_statistics"] is None
