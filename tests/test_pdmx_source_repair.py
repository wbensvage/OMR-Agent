import pytest
from omr_agent.data.pdmx_source_repair import apply_plan,text_sha
from omr_agent.data.pdmx import sha256
TEXT="X:1\nM:4/4\nL:1/4\nK:C\nC D E F|\n"
def plan(tmp_path,**updates):
    p=tmp_path/"source.txt";p.write_text("evidence",encoding="utf-8")
    r=dict(kind="source_notation_repair",input_text_sha256=text_sha(TEXT),
       source_evidence=[dict(path="source.txt",sha256=sha256(p))],
       allowed_changed_fields=["ties_and_notation"],edits=[])
    r.update(updates);return r
def test_unchanged_plan_never_invents_acceptance(tmp_path):
    r=plan(tmp_path);out,log=apply_plan(TEXT,r,tmp_path)
    assert out==TEXT and log["human_acceptance"]=="pending" and not log["training_eligible"]
def test_changed_input_rejected(tmp_path):
    with pytest.raises(ValueError,match="snapshot"):apply_plan(TEXT+" ",plan(tmp_path),tmp_path)
def test_changed_evidence_rejected(tmp_path):
    r=plan(tmp_path);(tmp_path/"source.txt").write_text("changed",encoding="utf-8")
    with pytest.raises(ValueError,match="evidence changed"):apply_plan(TEXT,r,tmp_path)
def test_repeated_context_is_not_first_match_replaced(tmp_path):
    r=plan(tmp_path,edits=[dict(before="\n",after=" ")])
    with pytest.raises(ValueError,match="Ambiguous"):apply_plan(TEXT,r,tmp_path)
def test_pitch_changes_cannot_be_hidden_as_notation_fix(tmp_path):
    r=plan(tmp_path,edits=[dict(before="C D E F",after="D D E F")])
    with pytest.raises(ValueError,match="Unexpected field"):apply_plan(TEXT,r,tmp_path)
def test_pitched_events_cannot_be_allowlisted(tmp_path):
    r=plan(tmp_path,allowed_changed_fields=["pitched_events"])
    with pytest.raises(ValueError,match="Disallowed"):apply_plan(TEXT,r,tmp_path)
def test_no_evidence_no_source_repair(tmp_path):
    with pytest.raises(ValueError,match="evidence required"):apply_plan(TEXT,plan(tmp_path,source_evidence=[]),tmp_path)
