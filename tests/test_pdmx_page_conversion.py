import pytest
from omr_agent.data.pdmx_page_conversion import convert_page_xml
XML='<score-partwise version="3.1"><part-list><score-part id="p"><part-name>Piano</part-name></score-part></part-list><part id="p"><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><staff>1</staff></note><backup><duration>4</duration></backup><note><rest measure="yes"/><duration>4</duration><voice>2</voice><staff>2</staff></note></measure></part></score-partwise>'
def test_preserve_empty_staff_explicit_and_pitch_unchanged(tmp_path):
    p=tmp_path/"source.musicxml";p.write_text(XML)
    r=convert_page_xml(p,tmp_path/"out",preserve_empty_voices=True)
    assert r["source_staff_count_preserved"] and r["pitched_events_preserved"]
    assert "--wev" in r["flags"] and not r["training_eligible"]
def test_original_file_not_modified_and_default_not_silently_changed(tmp_path):
    p=tmp_path/"source.musicxml";p.write_text(XML);before=p.read_bytes()
    r=convert_page_xml(p,tmp_path/"out")
    assert "--wev" not in r["flags"] and p.read_bytes()==before
def test_output_overwrite_refused(tmp_path):
    p=tmp_path/"source.musicxml";p.write_text(XML);out=tmp_path/"out";out.mkdir()
    with pytest.raises(ValueError,match="Output exists"):convert_page_xml(p,out,preserve_empty_voices=True)
