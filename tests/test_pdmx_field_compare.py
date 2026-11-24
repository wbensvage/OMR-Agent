from omr_agent.data.pdmx_field_compare import compare
def score(voice="1",div="1",duration="1",extra="",clef="G",staff="1"):
    return f"<score-partwise><part id='P1'><measure><attributes><divisions>{div}</divisions><clef><sign>{clef}</sign><line>2</line></clef></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>{duration}</duration><voice>{voice}</voice><staff>{staff}</staff>{extra}</note></measure></part></score-partwise>"
def test_voice_changes_detected_when_notes_identical():
    r=compare(score(),score(voice="2"))["fields"]
    assert r["pitched_events"]["equal"]
    assert not r["per_note_voices"]["equal"]
def test_equivalent_divisions_are_not_duration_damage():
    assert compare(score(),score(div="2",duration="2"))["all_compared_fields_equal"]
def test_clef_change_does_not_hide_behind_identical_pitch():
    r=compare(score(),score(clef="F"))["fields"]
    assert r["pitched_events"]["equal"] and not r["clefs"]["equal"]
def test_courtesy_parentheses_are_not_ignored():
    r=compare(score(extra='<accidental parentheses="yes">natural</accidental>'),score(extra='<accidental>natural</accidental>'))["fields"]
    assert r["pitched_events"]["equal"] and not r["ties_and_notation"]["equal"]
def test_staff_change_detected():
    assert not compare(score(),score(staff="2"))["fields"]["pitched_events"]["equal"]
def test_duration_change_detected():
    assert not compare(score(),score(duration="2"))["fields"]["pitched_events"]["equal"]
