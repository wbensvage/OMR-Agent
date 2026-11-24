import pytest
from omr_agent.data.pdmx_fingering_converter import derive_profile,OLD,NEW,convert_fingering_profile
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx import xml_root
def test_derivation_only_one_bound_statement():
    source=b"prefix\n"+OLD+b"\nsuffix\n"
    assert derive_profile(source)==b"prefix\n"+NEW+b"\nsuffix\n"
def test_changed_upstream_context_held():
    with pytest.raises(ValueError):derive_profile(b"changed upstream")
def test_duplicate_context_held():
    with pytest.raises(ValueError):derive_profile(OLD+OLD)
def xml(chord):
    second="<chord/>" if chord else ""
    return '<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>'+('<note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>whole</type></note>' if chord else '')+'<note>'+second+'<pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>whole</type><notations><technical><fingering>5</fingering></technical></notations></note></measure></part></score-partwise>'
@pytest.mark.parametrize("version",["v238","v245"])
@pytest.mark.parametrize("chord",[True,False])
def test_real_conversion_retains_fingering_pitch(tmp_path,version,chord):
    source=tmp_path/"source.musicxml";source.write_text(xml(chord))
    output=tmp_path/"converted"
    r=convert_fingering_profile(source,output,preserve_note_fingerings=True)
    assert r["returncode"]==0 and r["original_stock_unchanged"]
    parsed=abc2xml((output/"C0.abc").read_text(),version,preserve_merged_rests=True)
    assert parsed.ok,parsed.messages
    marked=[n for n in xml_root(parsed.output).findall(".//note") if n.find("notations/technical/fingering") is not None]
    assert len(marked)==1 and marked[0].findtext("pitch/step")=="G"
    assert marked[0].findtext("notations/technical/fingering")=="5"
