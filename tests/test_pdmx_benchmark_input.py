import json,hashlib
from pathlib import Path
from PIL import Image
import pytest
from omr_agent.data.pdmx_benchmark_input import load_benchmark_inputs,export_benchmark_inputs
def bundle(p,*,image=True):
 rows=[]
 for n in ("a","b"):
  d=p/n;d.mkdir();(d/"source.mxl").write_bytes(b"source")
  for c in ("C0","C1","C2"):(d/(c+".abc")).write_text("X:1\nK:C\nC|\n")
  row=dict(sample_id=n,source_mxl=n+"/source.mxl",candidates={c:n+"/"+c+".abc" for c in ("C0","C1","C2")},training_eligible=False,evaluation_eligible=False,reference_abc=None,image_origin="test original page")
  if image:Image.new("RGB",(4,6),"white").save(d/"fixed_source.png");row["image_png"]=n+"/fixed_source.png"
  rows.append(row)
 (p/"manifest.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
 hashes={str(f.relative_to(p)).replace("\\","/"):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob("*") if f.is_file()}
 (p/"SHA256.json").write_text(json.dumps(hashes));return rows
def test_actual_cpu_decode_and_candidate_read_no_gold(tmp_path):
 bundle(tmp_path);rows=load_benchmark_inputs(tmp_path,kind="bundle",condition="C1")
 assert len(rows)==2 and rows[0]["width"]==4 and rows[0]["height"]==6
 assert all(r["reference_abc"] is None and not r["training_eligible"] and not r["model_inference_executed"] for r in rows)
def test_export_avoids_copista_image_stem_cache_collision(tmp_path):
 p=tmp_path/"source";p.mkdir();bundle(p);out=tmp_path/"out"
 r=export_benchmark_inputs(p,out,kind="bundle",condition="C0")
 rows=[json.loads(s) for s in (out/"copista_manifest.jsonl").read_text().splitlines()]
 assert r["rows"]==2 and len({Path(x["image"]).stem for x in rows})==2
 assert all(set(x)=={"id","image"} for x in rows)
 assert len({Path(x["image"]).read_bytes() for x in rows})==1
def test_formal_purpose_refused_before_read(tmp_path):
 with pytest.raises(ValueError,match="development only"):load_benchmark_inputs(tmp_path,kind="bundle",condition="C0",purpose="evaluation")
def test_missing_source_image_not_replaced_with_svg(tmp_path):
 bundle(tmp_path,image=False)
 with pytest.raises(ValueError,match="Source image is missing"):load_benchmark_inputs(tmp_path,kind="bundle",condition="C0")
def test_formal_flag_upgrade_refused(tmp_path):
 bundle(tmp_path);p=tmp_path/"manifest.jsonl";rows=[json.loads(s) for s in p.read_text().splitlines()];rows[0]["training_eligible"]=True
 p.write_text("".join(json.dumps(r)+"\n" for r in rows));h=json.loads((tmp_path/"SHA256.json").read_text());h["manifest.jsonl"]=hashlib.sha256(p.read_bytes()).hexdigest();(tmp_path/"SHA256.json").write_text(json.dumps(h))
 with pytest.raises(ValueError,match="cannot upgrade"):load_benchmark_inputs(tmp_path,kind="bundle",condition="C0")
def test_synth_requires_explicit_official_condition(tmp_path):
 with pytest.raises(ValueError,match="official condition"):load_benchmark_inputs(tmp_path,kind="synth",condition="C2",revision="a"*40)
def test_existing_output_refused(tmp_path):
 with pytest.raises(ValueError,match="Output exists"):export_benchmark_inputs(tmp_path,tmp_path,kind="bundle",condition="C0")
def test_invalid_limit_refused(tmp_path):
 with pytest.raises(ValueError,match="Positive integer"):load_benchmark_inputs(tmp_path,kind="bundle",condition="C0",limit=True)
