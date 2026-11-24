import pytest
from omr_agent.data.pdmx_layout import source_page_ranges
def score(measures,extra=""):
    return '<score-partwise><part id="p">'+measures+'</part>'+extra+'</score-partwise>'
def test_boundary_ranges_are_contiguous_source_ordinals():
    r=source_page_ranges(score('<measure number="0"/><measure number="1"/><measure number="2"><print new-page="yes"/></measure>'))
    p=r["parts"][0]["pages"]
    assert [(x["start_measure_index"],x["end_measure_index"]) for x in p]==[(1,2),(3,3)]
    assert p[0]["printed_start_number"]=="0"
def test_system_break_does_not_create_page():
    r=source_page_ranges(score('<measure/><measure><print new-system="yes"/></measure>'))
    assert len(r["parts"][0]["pages"])==1
def test_initial_new_page_is_held_ambiguous():
    r=source_page_ranges(score('<measure><print new-page="yes"/></measure>'))
    assert r["flags"]==["initial_new_page_ambiguous:1"]
def test_multipart_ranges_not_summed_into_single_pdf_count():
    r=source_page_ranges(score('<measure/>','<part id="q"><measure/><measure><print new-page="yes"/></measure></part>'))
    assert [len(x["pages"]) for x in r["parts"]]==[1,2]
def test_namespaces_supported():
    r=source_page_ranges('<score-partwise xmlns="urn:x"><part id="p"><measure/></part></score-partwise>')
    assert r["parts"][0]["measure_count"]==1
def test_no_new_page_flag_does_not_split():
    r=source_page_ranges(score('<measure/><measure><print new-page="no"/></measure>'))
    assert len(r["parts"][0]["pages"])==1
def test_no_parts_rejected():
    with pytest.raises(ValueError,match="No MusicXML"):source_page_ranges("<score-partwise/>")
def test_empty_part_never_certified():
    r=source_page_ranges(score(""))
    assert r["flags"] and not r["source_pdf_correspondence_accepted"]
