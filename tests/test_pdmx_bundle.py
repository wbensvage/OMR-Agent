import json,hashlib
import pytest
from omr_agent.data.pdmx_bundle import load_bundle,asset,development_input
def fixture(p):
    r=dict(sample_id="s1",source_mxl="s.mxl",candidates={c:c+".abc" for c in ("C0","C1","C2")},
        reference_abc=None,training_eligible=False,evaluation_eligible=False)
    names=["s.mxl","C0.abc","C1.abc","C2.abc"]
    for n in names:(p/n).write_bytes(b"fixture")
    (p/"manifest.jsonl").write_text(json.dumps(r)+"\n",encoding="utf-8")
    h={n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in names+["manifest.jsonl"]}
    (p/"SHA256.json").write_text(json.dumps(h),encoding="utf-8")
    return r
def test_development_never_invents_gold(tmp_path):
    fixture(tmp_path);r=load_bundle(tmp_path)
    assert development_input(tmp_path,r[0])["reference_abc"] is None
@pytest.mark.parametrize("purpose",["training","evaluation"])
def test_usage_gate(tmp_path,purpose):
    fixture(tmp_path)
    with pytest.raises(ValueError,match="not cleared"):load_bundle(tmp_path,purpose)
def test_tampering(tmp_path):
    fixture(tmp_path);(tmp_path/"C0.abc").write_bytes(b"tampered")
    with pytest.raises(ValueError,match="Checksum"):load_bundle(tmp_path)
@pytest.mark.parametrize("p",["../outside","C:/outside","/outside","a/../../outside"])
def test_path_escape(tmp_path,p):
    with pytest.raises(ValueError):asset(tmp_path,p)
def test_string_true_is_not_approval(tmp_path):
    r=fixture(tmp_path);r["training_eligible"]="true"
    (tmp_path/"manifest.jsonl").write_text(json.dumps(r)+"\n",encoding="utf-8")
    with pytest.raises(ValueError,match="not cleared"):load_bundle(tmp_path,"training")
def test_duplicate_id(tmp_path):
    r=fixture(tmp_path);(tmp_path/"manifest.jsonl").write_text((json.dumps(r)+"\n")*2,encoding="utf-8")
    with pytest.raises(ValueError,match="duplicate"):load_bundle(tmp_path)
