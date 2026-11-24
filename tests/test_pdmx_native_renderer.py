import json,pytest
from omr_agent.data.pdmx_native_renderer import validate_plan,render_development,digest,PROFILE
def setup_plan(tmp_path):
    a=tmp_path/"a.abc";a.write_text("K:C\nC\n")
    exe=tmp_path/"engine.exe";exe.write_bytes(b"fixture")
    e=tmp_path/"evidence.txt";e.write_text("reviewed source")
    p=tmp_path/"plan.json"
    d=dict(profile=PROFILE,input_sha256=digest(a),engine_sha256=digest(exe),source_visual_reviewed=True,training_eligible=False,evaluation_eligible=False,evidence=[dict(path=e.name,sha256=digest(e))])
    p.write_text(json.dumps(d))
    return a,exe,p,d
def test_valid_hash_bound_plan(tmp_path):
    a,e,p,d=setup_plan(tmp_path)
    assert validate_plan(a,e,p)==d
def test_changed_input_rejected(tmp_path):
    a,e,p,d=setup_plan(tmp_path);a.write_text("changed")
    with pytest.raises(ValueError):validate_plan(a,e,p)
def test_changed_evidence_rejected(tmp_path):
    a,e,p,d=setup_plan(tmp_path);(tmp_path/"evidence.txt").write_text("changed")
    with pytest.raises(ValueError):validate_plan(a,e,p)
def test_evidence_path_escape_rejected(tmp_path):
    a,e,p,d=setup_plan(tmp_path);d["evidence"][0]["path"]="../outside";p.write_text(json.dumps(d))
    with pytest.raises(ValueError):validate_plan(a,e,p)
def test_formal_purpose_rejected(tmp_path):
    with pytest.raises(ValueError):render_development("x",tmp_path/"out",engine="e",purpose="training")
def test_experiment_without_plan_rejected(tmp_path):
    with pytest.raises(ValueError):render_development("x",tmp_path/"out",engine="e",experimental=True)
