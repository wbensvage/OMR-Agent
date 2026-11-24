import json,hashlib,base64,pytest
from omr_agent.data.pdmx_synth_fixture import load_synth_fixture,synth_development_input
REV="a"*40
def fixture(p):
    image=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
    (p/"i.png").write_bytes(image);(p/"t.abc").write_text("X:1\nK:C\nC|\n")
    row=dict(sample_id="s",revision=REV,official_split="train",raw_parquet_sha256="0"*64,training_eligible=False,evaluation_eligible=False,already_observed_development=True,row_in_shard=0,image="i.png",image_sha256=hashlib.sha256(image).hexdigest(),official_transcription="t.abc",transcription_sha256=hashlib.sha256((p/"t.abc").read_bytes()).hexdigest(),width=1,height=1,image_format="PNG",image_origin="official")
    (p/"receipt.json").write_text(json.dumps(dict(repository="guangyangmusic/PDMX-Synth",revision=REV,split="train",rows=1,raw_sha256="0"*64)))
    write_rows(p,[row]);return row
def write_rows(p,rows):
    (p/"manifest.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
    (p/"SHA256.json").write_text(json.dumps({n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in ("i.png","t.abc","manifest.jsonl")}))
def test_valid_fixture_never_invents_gold(tmp_path):
    fixture(tmp_path);r=load_synth_fixture(tmp_path,expected_revision=REV)
    assert synth_development_input(tmp_path,r[0])["reference_abc"] is None
def test_formal_purpose_refused(tmp_path):
    with pytest.raises(ValueError,match="development only"):load_synth_fixture(tmp_path,expected_revision=REV,purpose="evaluation")
def test_image_tampering_rejected(tmp_path):
    fixture(tmp_path);(tmp_path/"i.png").write_bytes(b"bad")
    with pytest.raises(ValueError,match="checksum"):load_synth_fixture(tmp_path,expected_revision=REV)
def test_wrong_pinned_revision_rejected(tmp_path):
    fixture(tmp_path)
    with pytest.raises(ValueError,match="mismatch"):load_synth_fixture(tmp_path,expected_revision="b"*40)
def test_path_escape_rejected(tmp_path):
    r=fixture(tmp_path);r["image"]="../outside.png";write_rows(tmp_path,[r])
    with pytest.raises(ValueError,match="Unsafe"):load_synth_fixture(tmp_path,expected_revision=REV)
def test_string_false_not_valid_eligibility(tmp_path):
    r=fixture(tmp_path);r["training_eligible"]="false";write_rows(tmp_path,[r])
    with pytest.raises(ValueError,match="eligibility"):load_synth_fixture(tmp_path,expected_revision=REV)
def test_dimension_tampering_rejected(tmp_path):
    r=fixture(tmp_path);r["width"]=2;write_rows(tmp_path,[r])
    with pytest.raises(ValueError,match="metadata"):load_synth_fixture(tmp_path,expected_revision=REV)
