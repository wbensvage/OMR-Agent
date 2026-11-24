import pytest
from omr_agent.data.pdmx_page_excerpt import build_page_excerpt
from omr_agent.data.pdmx import xml_root
def score(a="",b=""):
    return '<score-partwise><part id="p"><measure number="1"><attributes><divisions>4</divisions><clef><sign>F</sign><line>4</line></clef></attributes>'+a+'</measure><measure number="2"><print new-page="yes"/>'+b+'</measure></part></score-partwise>'
def test_attributes_carried_without_changing_note():
    xml,record=build_page_excerpt(score(b='<note><rest/><duration>4</duration></note>'),2)
    r=xml_root(xml)
    assert r.findtext("part/measure/attributes/divisions")=="4" and record["note_nodes_unchanged"]
def test_existing_initial_attribute_overrides_inheritance():
    xml,record=build_page_excerpt(score(b='<attributes><clef><sign>G</sign><line>2</line></clef></attributes>'),2)
    assert len(xml_root(xml).findall("part/measure/attributes/clef"))==1
def test_open_tie_entry_or_exit_is_refused():
    a='<note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><tie type="start"/></note>'
    for p in (1,2):
        with pytest.raises(ValueError,match="boundary"):build_page_excerpt(score(a=a),p)
def test_repeat_source_refused():
    with pytest.raises(ValueError,match="Repeat"):build_page_excerpt(score(a='<barline><repeat direction="forward"/></barline>'),2)
def test_invalid_page_refused():
    with pytest.raises(ValueError,match="Invalid"):build_page_excerpt(score(),3)
def test_source_first_new_page_is_not_silently_repaired():
    with pytest.raises(ValueError,match="unambiguous"):build_page_excerpt(score(a='<print new-page="yes"/>'),2)
