"""Offline combined-image/text Legato token audit. No model/trainer/download."""
import argparse,hashlib,json,os,socket,sys
from pathlib import Path
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def block_network(*a,**k):raise RuntimeError("HF/network forbidden in offline token audit")
def offline():
 for k in ("HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE","HF_DATASETS_OFFLINE"):os.environ[k]="1"
 socket.create_connection=block_network;socket.getaddrinfo=block_network
 socket.socket.connect=block_network;socket.socket.connect_ex=block_network
def finite_limit(value):
 return type(value) is int and 0<value<1000000
def budgets(tokenizer,config):
 token=getattr(tokenizer,"model_max_length",None)
 model=config.get("text_config",{}).get("max_position_embeddings")
 if not finite_limit(token) or not finite_limit(model):raise ValueError("UNKNOWN_REAL_TOKENIZER_OR_MODEL_BUDGET")
 if token>model:raise ValueError("COLLATOR_PADDING_EXCEEDS_MODEL_POSITION_BUDGET")
 return token,model
def as_list(x):return x.tolist() if hasattr(x,"tolist") else x
def audit_example(processor,config,row):
 result=dict(sample_id=row["sample_id"],condition=row["condition"],role=row["role"],status="held",truncated=False)
 try:
  maximum,model=budgets(processor.tokenizer,config)
  mask_ids=list(processor.tokenizer.additional_special_tokens_ids)
  pad=processor.tokenizer.pad_token_id
  if type(pad) is not int or any(type(n) is not int for n in mask_ids):raise ValueError("UNSUPPORTED_SPECIAL_TOKEN_MASK")
  mask_ids=sorted(set(mask_ids+[pad]));image_id=processor.image_token_id
  if type(image_id) is not int or image_id not in mask_ids:raise ValueError("IMAGE_TOKEN_NOT_MASKED_BY_UPSTREAM_LABEL_POLICY")
  # Exact upstream joint image+text call, except truncation is forbidden and first pass is unpadded.
  raw=processor(images=[row["image"]],text=[row["transcription"]],return_num_tiles=True,truncation=False,padding=False,return_tensors=None)
  ids=as_list(raw["input_ids"])[0];tiles=raw["num_tiles"]
  if any(type(t) is not int for t in ids):raise ValueError("NON_INTEGER_TOKEN_ID")
  result.update(untruncated_joint_tokens=len(ids),tokenizer_padding_max_length=maximum,model_max_position_embeddings=model,num_tiles=tiles,image_token_count=ids.count(image_id),image_token_id=image_id,label_mask_ids=mask_ids,bos_token_id=processor.tokenizer.bos_token_id,eos_token_id=processor.tokenizer.eos_token_id,bos_is_masked=processor.tokenizer.bos_token_id in mask_ids,eos_is_masked=processor.tokenizer.eos_token_id in mask_ids)
  if len(ids)>maximum:raise ValueError("OVER_LENGTH_NO_TRUNCATION_ALLOWED")
  # Preserve the actual upstream second-call generation-prompt semantics, no silent truncation.
  prompt=processor(num_tiles=tiles,truncation=False,padding=True,return_tensors=None)
  prompt_ids=as_list(prompt["input_ids"])[0]
  if len(prompt_ids)>maximum:raise ValueError("GENERATION_PROMPT_OVER_LIMIT")
  padded=processor(images=[row["image"]],text=[row["transcription"]],return_num_tiles=True,truncation=False,padding="max_length",return_tensors="pt")
  padded_ids=as_list(padded["input_ids"])[0];attention=as_list(padded["attention_mask"])[0]
  if len(padded_ids)!=maximum or len(attention)!=maximum:raise ValueError("ACTUAL_MAX_LENGTH_PADDING_NOT_AS_EXPECTED")
  if [t for t,m in zip(padded_ids,attention) if m]!=ids:raise ValueError("PADDED_CALL_CHANGED_UNTRUNCATED_ACTIVE_IDS")
  reference=[-100 if t in mask_ids else t for t in padded_ids]
  # Real tensors additionally replay exact upstream torch predicate. Fake tests use only the reference.
  labels_exact_torch=False
  if hasattr(padded["input_ids"],"clone"):
   import torch
   tensor=padded["input_ids"];labels=tensor.clone().masked_fill(torch.isin(tensor,torch.tensor(mask_ids,device=tensor.device)),-100)
   if as_list(labels)[0]!=reference:raise ValueError("UPSTREAM_LABEL_MASK_DISAGREEMENT")
   labels_exact_torch=True
  text_ids=as_list(processor(text=[row["transcription"]],add_special_tokens=False,truncation=False,padding=False,return_tensors=None)["input_ids"])[0]
  result.update(status="measured_untruncated",generation_prompt_tokens=len(prompt_ids),text_only_no_special_tokens=len(text_ids),joint_minus_text_count=len(ids)-len(text_ids),special_token_counts={str(k):ids.count(k) for k in mask_ids},padded_tokens=len(padded_ids),supervised_label_tokens=sum(t!=-100 for t in reference),masked_label_tokens=sum(t==-100 for t in reference),exact_torch_mask_replayed=labels_exact_torch,input_ids_sha256=hashlib.sha256(json.dumps(ids).encode()).hexdigest())
 except Exception as error:
  result.update(reason=str(error),error_type=type(error).__name__)
 return result
def validate_views(views):
 if set(views)!={"C0","S7_C2"}:raise ValueError("Two exact conditions required")
 for role in ("train","val"):
  aa=[r for r in views["C0"] if r["role"]==role];bb=[r for r in views["S7_C2"] if r["role"]==role]
  if not aa or len(aa)!=len(bb):raise ValueError("Missing condition rows")
  if len({r["sample_id"] for r in aa})!=len(aa):raise ValueError("Duplicate ID")
  if [(r["sample_id"],r["image_sha256"]) for r in aa]!=[(r["sample_id"],r["image_sha256"]) for r in bb]:raise ValueError("Condition image SHA or order mismatch")
  for row in aa+bb:
   if hashlib.sha256(row["image_bytes"]).hexdigest()!=row["image_sha256"]:raise ValueError("Actual image SHA mismatch")
def local_asset_gate(root,permission):
 root=Path(root);missing=[]
 for name in ("config.json","preprocessor_config.json","tokenizer_config.json","tokenizer.json"):
  if not (root/name).is_file():missing.append(str(root/name))
 if permission is None or not Path(permission).is_file():missing.append("LOCAL_ASSET_PERMISSION_AND_SHA_RECEIPT_MISSING")
 if missing:return dict(status="BLOCKED_BEFORE_DATA_PROCESSOR",missing=missing,data_loaded=False,processor_loaded=False,actual96_token_statistics=None)
 receipt=json.loads(Path(permission).read_text(encoding="utf8"))
 if receipt.get("permission_confirmed") is not True or receipt.get("purpose")!="engineering_token_audit" or Path(receipt.get("processor_root","")).resolve()!=root.resolve():raise ValueError("Permission receipt not approved for this exact local processor")
 hashes=receipt.get("asset_sha256",{})
 if not hashes:raise ValueError("Exact local asset SHA missing")
 for rel,digest in hashes.items():
  p=Path(rel)
  if p.is_absolute() or ".." in p.parts or not (root/p).is_file() or sha(root/p)!=digest:raise ValueError("Local asset hash/path failure")
 if not {"config.json","preprocessor_config.json","tokenizer_config.json","tokenizer.json"}<=set(hashes):raise ValueError("Asset receipt incomplete")
 config=json.loads((root/"config.json").read_text(encoding="utf8"))
 if config.get("model_type")!="legato":raise ValueError("Unsupported processor/model config")
 return None
def real_audit(asset_root,permission,dataset_root,source_root):
 offline()
 blocked=local_asset_gate(asset_root,permission)
 if blocked:return blocked
 # This branch is never reached in the current missing-assets invocation.
 # Import only fixed local official classes; never trust_remote_code or model weights.
 import importlib.metadata
 if importlib.metadata.version("transformers")!="4.54.0":raise ValueError("UNVERIFIED_UPSTREAM_TRANSFORMERS_RUNTIME_EXPECTS_4_54_0")
 sys.path.insert(0,str(Path(source_root).resolve()))
 from legato.models.processing_legato import LegatoProcessor
 from datasets import load_from_disk,Image
 from PIL import Image as PILImage
 import io
 processor=LegatoProcessor.from_pretrained(str(Path(asset_root).resolve()),local_files_only=True)
 config=json.loads((Path(asset_root)/"config.json").read_text(encoding="utf8"))
 budgets(processor.tokenizer,config)
 views={}
 for condition in ("C0","S7_C2"):
  dataset=load_from_disk(str(Path(dataset_root)/condition))
  if set(dataset)!={"train","val"} or len(dataset["train"])!=32 or len(dataset["val"])!=16:raise ValueError("Fixed96 denominator changed")
  rows=[]
  for role in ("train","val"):
   for row in dataset[role].cast_column("image",Image(decode=False)):
    binary=row["image"]["bytes"]
    if not binary:raise ValueError("Embedded image bytes missing")
    rows.append(dict(sample_id="pdmx-synth-train-"+row["filename"],condition=condition,role=role,image_bytes=binary,image_sha256=hashlib.sha256(binary).hexdigest(),transcription=row["transcription"]))
  views[condition]=rows
 validate_views(views);results=[]
 for condition in ("C0","S7_C2"):
  for row in views[condition]:
   with PILImage.open(io.BytesIO(row["image_bytes"])) as image:
    actual=dict(row,image=image.convert("RGB"));results.append(audit_example(processor,config,actual))
 return dict(status="COMPLETE_WITH_HELD" if any(r["status"]!="measured_untruncated" for r in results) else "COMPLETE_UNTRUNCATED_TOKEN_DIAGNOSTIC",rows=96,results=results,actual96_token_statistics=dict(measured=sum(r["status"]=="measured_untruncated" for r in results),held=sum(r["status"]!="measured_untruncated" for r in results)),data_loaded=True,processor_loaded=True,training_authorized=False)
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument("--asset-root",type=Path,required=True);p.add_argument("--permission-receipt",type=Path);p.add_argument("--dataset-root",type=Path,required=True);p.add_argument("--source-root",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
 if a.output.exists():raise ValueError("Refuse overwrite")
 try:result=real_audit(a.asset_root,a.permission_receipt,a.dataset_root,a.source_root)
 except Exception as e:result=dict(status="BLOCKED_UNSUPPORTED",reason=str(e),error_type=type(e).__name__,actual96_token_statistics=None)
 result.update(network_requests=0,trainer_started=False,model_loaded=False,token_statistics_do_not_grant_training_eligibility=True)
 a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8");print(json.dumps({k:result[k] for k in ("status","actual96_token_statistics","trainer_started","model_loaded")}))
 sys.exit(3 if result["status"].startswith("BLOCKED") else 0)
if __name__=="__main__":main()
