import json,hashlib
import pytest
from omr_agent.data.pdmx_bundle import load_bundle,development_input
def fixture(p,include_hash=True):
    row=dict(sample_id="s1",source_mxl="source.mxl",image_png="fixed.png",
        candidates={c:c+".abc" for c in ("C0","C1","C2")},
        reference_abc=None,training_eligible=False,evaluation_eligible=False)
    files=["source.mxl","fixed.png","C0.abc","C1.abc","C2.abc"]
    for f in files:(p/f).write_bytes(b"fixture")
    (p/"manifest.jsonl").write_text(json.dumps(row)+"\n",encoding="utf-8")
    h={f:hashlib.sha256((p/f).read_bytes()).hexdigest() for f in files+["manifest.jsonl"] if include_hash or f!="fixed.png"}
    (p/"SHA256.json").write_text(json.dumps(h),encoding="utf-8")
def test_all_conditions_use_identical_image(tmp_path):
    fixture(tmp_path);r=load_bundle(tmp_path)[0]
    assert len({development_input(tmp_path,r,c)["image_png"] for c in ("C0","C1","C2")})==1
def test_tampered_image_rejected(tmp_path):
    fixture(tmp_path);(tmp_path/"fixed.png").write_bytes(b"tampered")
    with pytest.raises(ValueError,match="Checksum"):load_bundle(tmp_path)
def test_unhashed_image_rejected(tmp_path):
    fixture(tmp_path,False)
    with pytest.raises(ValueError,match="checksum missing"):load_bundle(tmp_path)
def test_missing_image_rejected(tmp_path):
    fixture(tmp_path);(tmp_path/"fixed.png").unlink()
    with pytest.raises(ValueError,match="Missing"):load_bundle(tmp_path)
