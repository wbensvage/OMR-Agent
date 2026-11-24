from omr_agent.data.pdmx_task_target import build_target, without_fingering
from omr_agent.data.pdmx import xml_root
BASE="X:1\nM:4/4\nL:1/4\nK:C\n!1!C !fermata!D E F |\n"
def test_default_identity():
    r=build_target(BASE)
    assert r["status"]=="development_target_checked"
    assert r["output_text"]==BASE
    assert not r["edits"]
def test_explicit_fingering_changes_only_expected_xml_field():
    r=build_target(BASE,remove_fingerings=True)
    assert r["status"]=="development_target_checked"
    assert "!1!" not in r["output_text"] and "!fermata!" in r["output_text"]
    assert len(r["edits"])==1
    assert all(x["expected_target_fields_equal"] for x in r["readers"].values())
def test_structure_and_custom_macro_preserved():
    text="X:1\nU:1=!accent!\nM:4/4\nK:C\n!1!C4 |\n"
    r=build_target(text,remove_fingerings=True)
    assert r["output_text"]==text and not r["edits"]
def test_xml_only_removes_fingering():
    text='<score-partwise><part><measure><note><notations><technical><fingering>2</fingering><up-bow/></technical><slur type="start"/></notations></note></measure></part></score-partwise>'
    root=xml_root(without_fingering(text))
    assert root.find(".//fingering") is None
    assert root.find(".//up-bow") is not None
    assert root.find(".//slur") is not None
def test_no_formal_qualification():
    r=build_target(BASE,remove_fingerings=True)
    assert r["training_eligible"] is False and r["evaluation_eligible"] is False
def test_missing_fingering_does_not_remove_other_empty_notation():
    text='<score-partwise><part><measure><note><notations><technical/></notations></note></measure></part></score-partwise>'
    assert xml_root(without_fingering(text)).find(".//technical") is not None
