import json,hashlib,pytest
from omr_agent.data.pdmx_quality import load_current_candidates
def make(p,rows=None):
    rows=rows if rows is not None else [dict(sample_id="a",route="piano_quality_review_pending",near_candidate_component_id="c",training_eligible=False,evaluation_eligible=False)]
    f=p/"candidates.jsonl";f.write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf-8")
    pointer=p/"pointer.json";pointer.write_text(json.dumps(dict(manifest="candidates.jsonl",sha256=hashlib.sha256(f.read_bytes()).hexdigest())),encoding="utf-8")
    return rows
def test_valid_candidate_pointer(tmp_path):
    rows=make(tmp_path);assert load_current_candidates(tmp_path,"pointer.json")[0]==rows
def test_manifest_hash_tampering_rejected(tmp_path):
    make(tmp_path);(tmp_path/"candidates.jsonl").write_text("{}\n")
    with pytest.raises(ValueError,match="checksum"):load_current_candidates(tmp_path,"pointer.json")
def test_escaping_manifest_rejected(tmp_path):
    make(tmp_path);(tmp_path/"pointer.json").write_text(json.dumps(dict(manifest="../outside",sha256="x")))
    with pytest.raises(ValueError,match="Unsafe"):load_current_candidates(tmp_path,"pointer.json")
def test_duplicate_rows_rejected(tmp_path):
    rows=make(tmp_path);make(tmp_path,rows*2)
    with pytest.raises(ValueError,match="duplicate"):load_current_candidates(tmp_path,"pointer.json")
@pytest.mark.parametrize("value",[True,"false",0,None])
def test_candidate_receipt_never_authorizes_formal_use(tmp_path,value):
    rows=make(tmp_path);rows[0]["training_eligible"]=value;make(tmp_path,rows)
    with pytest.raises(ValueError,match="cannot grant"):load_current_candidates(tmp_path,"pointer.json")
def test_unknown_route_rejected(tmp_path):
    rows=make(tmp_path);rows[0]["route"]="ready_for_training";make(tmp_path,rows)
    with pytest.raises(ValueError,match="Unknown"):load_current_candidates(tmp_path,"pointer.json")
