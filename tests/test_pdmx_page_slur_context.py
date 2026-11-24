import pytest
from pathlib import Path
from omr_agent.data.pdmx_page_slur_context import inspect_page_slur_context
def note(kind=None,number="1",voice="1",staff="1"):
 marks=("<notations><slur number='"+number+"' type='"+kind+"'/></notations>") if kind else ""
 return "<note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><voice>"+voice+"</voice><staff>"+staff+"</staff>"+marks+"</note>"
def score(*bodies):return "<score-partwise><part id='P1'>"+''.join("<measure number='7'><attributes><divisions>1</divisions></attributes>"+b+"</measure>" for b in bodies)+"</part></score-partwise>"
def test_closed_within_page_has_no_boundary_obstruction():
 r=inspect_page_slur_context(score(note("start")+note("stop")),1,1)
 assert r["status"]=="no_detected_slur_boundary_obstruction" and len(r["complete_source_edges"])==1
def test_incoming_and_outgoing_use_source_ordinals_not_printed_number():
 a=score(note("start"),note(),note("stop"))
 incoming=inspect_page_slur_context(a,2,3);outgoing=inspect_page_slur_context(a,1,2)
 assert incoming["incoming_open_slurs"] and not incoming["outgoing_open_slurs"]
 assert outgoing["outgoing_open_slurs"] and not outgoing["incoming_open_slurs"]
 assert incoming["printed_start_number"]=="7" and incoming["source_start_measure_index"]==2
@pytest.mark.parametrize("staff,voice",[("2","1"),("1","2")])
def test_same_number_cross_identity_is_not_auto_matched(staff,voice):
 r=inspect_page_slur_context(score(note("start"),note("stop",staff=staff,voice=voice)),1,2)
 assert r["outgoing_open_slurs"]
 assert any(i["kind"]=="slur_voice_or_staff_transfer_not_automatically_matched" for i in r["issues_within_page"])
def test_continue_keeps_open_until_exact_stop():
 r=inspect_page_slur_context(score(note("start"),note("continue"),note("stop")),2,2)
 assert r["incoming_open_slurs"] and r["outgoing_open_slurs"]
 assert r["outgoing_open_slurs"][0]["continuations"]
def test_colliding_starts_do_not_disappear_on_single_stop():
 r=inspect_page_slur_context(score(note("start")+note("start")+note("stop")),1,1)
 assert len(r["outgoing_open_slurs"])==2
 assert any(i["kind"]=="ambiguous_stop_or_continue_multiple_open_starts" for i in r["issues_within_page"])
def test_orphan_endpoint_is_held_without_invented_start():
 r=inspect_page_slur_context(score(note("stop")),1,1)
 assert r["status"].startswith("held") and not r["complete_source_edges"]
 assert r["issues_within_page"][0]["kind"]=="orphan_slur_stop"
@pytest.mark.parametrize("sid",["QmV5eNfBxTnQ1YRaTTbU2pubfwWcMCEt5cftQJThqbBQ45","QmYUHRinw5nR5pcLBSZhYxFu43gUVA6ZBvkcMtY911xNRp"])
@pytest.mark.integration
def test_real_frozen_excerpt_negative_control_retains_orphan_evidence(sid):
 p=Path(__file__).resolve().parents[1]/"data/PDMX/formal_pilot_frozen8_20261120_01/bundle/samples"/sid/"page_excerpt.musicxml"
 if not p.is_file():
  pytest.skip("Local original-score asset is not distributed in Git")
 from omr_agent.data.pdmx import xml_root
 xml=p.read_bytes();n=len(xml_root(xml).find("part").findall("measure"))
 r=inspect_page_slur_context(xml,1,n)
 assert r["status"].startswith("held")
 assert r["issues_within_page"] or r["outgoing_open_slurs"]
