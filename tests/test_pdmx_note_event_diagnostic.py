import pytest
from omr_agent.data.pdmx_note_event_diagnostic import diagnose
H="a"*64
def xml(step="C",duration="1",div="2",staff="1",alter="0",extra="",attr="",voice="1",measures=1):
 note=f"<note><pitch><step>{step}</step><alter>{alter}</alter><octave>4</octave></pitch><duration>{duration}</duration><voice>{voice}</voice><staff>{staff}</staff></note>"
 return "<score-partwise><part id='P1'>"+ "".join(f"<measure number='{m}'><attributes><divisions>{div}</divisions><staves>2</staves>{attr}</attributes>"+note+extra+"</measure>" for m in range(measures))+"</part></score-partwise>"
def d(target_xml,prediction_xml,**kw):
 return diagnose(target_xml,prediction_xml,target_image_sha256=kw.get("a",H),prediction_image_sha256=kw.get("b",H),expected_staves=2)
def test_fraction_normalization_is_exact():
 r=d(xml(duration="1",div="2"),xml(duration="2",div="4"))
 assert r["distance"]==0 and r["status"]=="measured_development_diagnostic"
def test_wrong_pitch_is_not_equal():
 assert d(xml(),xml(step="D"))["distance"]==1
def test_duplicate_notes_keep_multiplicity():
 dup="<note><chord/><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><staff>1</staff></note>"
 r=d(xml(),xml(extra=dup));assert r["distance"]==pytest.approx(1/3)
def test_wrong_staff_not_optimally_reassigned():
 assert d(xml(),xml(staff="2"))["distance"]==1
def test_fraction_duration_change_is_detected():
 assert d(xml(duration="1",div="2"),xml(duration="3",div="4"))["distance"]==1
@pytest.mark.parametrize("attr,reason",[("<transpose><chromatic>0</chromatic></transpose>","transpose_not_supported"),("<direction><direction-type><octave-shift type='up'/></direction-type></direction>","ottava_not_supported")])
def test_unsupported_context_held(attr,reason):
 r=d(xml(),xml(attr=attr));assert r["status"]=="held" and reason in r["reason"]
def test_microtone_not_truncated():
 r=d(xml(),xml(alter="0.5"));assert r["reason"]=="prediction_microtone_not_supported"
def test_multipart_not_flattened():
 b=xml().replace("</score-partwise>","<part id='P2'><measure/></part></score-partwise>")
 assert "single_part_required" in d(xml(),b)["reason"]
def test_image_mismatch_refused():
 assert d(xml(),xml(),b="b"*64)["reason"]=="image_sha_mismatch"
def test_measure_difference_not_silently_aligned():
 assert d(xml(),xml(measures=2))["reason"]=="measure_count_mismatch_no_automatic_time_alignment"
def test_voice_is_distribution_only_not_in_main_distance():
 r=d(xml(),xml(voice="9"))
 assert r["distance"]==0 and r["target"]["voice_distribution"]!=r["prediction"]["voice_distribution"]
def test_missing_prediction_kept_as_held_not_zero_error():
 r=d(xml(),None);assert r["distance"] is None and r["reason"]=="prediction_missing"
