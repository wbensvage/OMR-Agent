from omr_agent.data.pdmx_layout import boundary_contexts
def score(first,second):
    return '<score-partwise><part id="p"><measure number="1">'+first+'</measure><measure number="2"><print new-page="yes"/>'+second+'</measure></part></score-partwise>'
def note(kind="",voice="1",staff="1"):
    return '<note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><voice>'+voice+'</voice><staff>'+staff+'</staff>'+('<tie type="'+kind+'"/>' if kind else '')+'</note>'
def test_inherited_attributes_retained_as_evidence():
    r=boundary_contexts(score('<attributes><divisions>4</divisions><clef><sign>F</sign><line>4</line></clef></attributes>',""))["boundaries"][0]
    assert "clef:1" in r["inherited_attributes"] and not r["automatic_page_label_acceptance"]
def test_open_tie_at_boundary_is_not_dropped():
    r=boundary_contexts(score(note("start"),note("stop")))["boundaries"][0]
    assert r["flags"]==["open_source_ties"] and len(r["open_ties"])==1
def test_stopped_tie_before_boundary_is_closed():
    r=boundary_contexts(score(note("start")+note("stop"),""))["boundaries"][0]
    assert not r["open_ties"]
def test_same_pitch_other_voice_does_not_close_tie():
    r=boundary_contexts(score(note("start","1")+note("stop","2"),""))["boundaries"][0]
    assert len(r["open_ties"])==1
def test_cross_staff_same_voice_tie_can_close():
    r=boundary_contexts(score(note("start","1","1")+note("stop","1","2"),""))["boundaries"][0]
    assert not r["open_ties"]
def test_open_wedge_and_offset_flagged():
    first='<direction><direction-type><wedge type="crescendo"/></direction-type><offset>1</offset></direction>'
    r=boundary_contexts(score(first,""))["boundaries"][0]
    assert "open_wedge" in r["flags"] and "direction_offsets_need_timing_interpretation" in r["flags"]
