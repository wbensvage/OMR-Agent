from omr_agent.data.pdmx_tie_audit import inspect_ties
def note(step="C",ties="",staff="1",voice="1"):
    return f"<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>1</duration><voice>{voice}</voice><staff>{staff}</staff>{ties}</note>"
def score(notes,extra=""):
    return "<score-partwise><part id='P1'><measure><attributes><divisions>1</divisions></attributes>"+notes+extra+"</measure></part></score-partwise>"
def test_adjacent_same_pitch_tie_is_not_flagged():
    r=inspect_ties(score(note(ties='<tie type="start"/>')+note(ties='<tie type="stop"/>')))
    assert r["tie_starts"]==1 and r["next_same_pitch_with_stop"]==1 and not r["findings"]
def test_intervening_pitch_with_later_stop_needs_review():
    r=inspect_ties(score(note(ties='<tie type="start"/>')+note("D")+note(ties='<tie type="stop"/>')))
    assert r["findings"][0]["reason"]=="nonadjacent_same_pitch_stop"
    assert r["findings"][0]["decision"]=="independent_source_review_required"
def test_rest_does_not_become_valid_tie_target():
    r=inspect_ties(score(note(ties='<tie type="start"/>')+"<note><rest/><duration>1</duration></note>"))
    assert r["findings"][0]["reason"]=="unresolved_tie_target"
def test_same_pitch_in_another_voice_does_not_clear_tie():
    r=inspect_ties(score(note(ties='<tie type="start"/>')+note(ties='<tie type="stop"/>',voice="2")))
    assert r["findings"]
def test_cross_staff_same_voice_can_still_have_pitch_match():
    r=inspect_ties(score(note(ties='<tie type="start"/>')+note(ties='<tie type="stop"/>',staff="2")))
    assert not r["findings"]
def test_repeat_context_is_preserved_not_called_invalid_music():
    r=inspect_ties(score(note(ties='<tie type="start"/>'),'<barline><repeat direction="backward"/></barline>'))
    assert r["findings"][0]["repeat_or_ending_context"]
