from omr_agent.data.pdmx_voice_alignment import compare_voice_labels
from omr_agent.data.pdmx_field_compare import compare
def xml(voice="5",rest_durations=(4,),visible=True):
    rest="".join('<note'+(' print-object="no"' if not visible else '')+'><rest/><duration>'+str(d)+'</duration><voice>'+voice+'</voice><staff>2</staff></note>' for d in rest_durations)
    return '<score-partwise><part><measure><attributes><divisions>1</divisions></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><staff>1</staff></note><backup><duration>4</duration></backup>'+rest+'</measure></part></score-partwise>'
def test_empty_voice_stays_held_without_rest_evidence():
    assert compare_voice_labels(xml(),xml("2"))["status"]=="held_voice_identity_unresolved"
def test_explicit_rest_timing_supports_unique_mapping():
    r=compare_voice_labels(xml(),xml("2"),include_rests=True)
    assert r["status"]=="exact_voice_label_bijection_with_rest_timing"
    assert len(r["mapping"])==2 and r["includes_rest_timing"] is True
def test_rest_split_is_not_identity():
    r=compare_voice_labels(xml(),xml("2",(2,2)),include_rests=True)
    assert r["total_pitched_events_equal"] and not r["total_event_evidence_equal"]
    assert r["status"]=="held_rest_event_difference"
def test_rest_visibility_is_not_certified_by_timing_correspondence():
    a=xml("5",visible=True);b=xml("2",visible=False)
    r=compare_voice_labels(a,b,include_rests=True)
    assert r["status"]=="exact_voice_label_bijection_with_rest_timing"
    assert compare(a,b)["fields"]["rests"]["equal"] is False
    assert r["training_eligible"] is False and r["evaluation_eligible"] is False
