from omr_agent.data.pdmx_notation_fidelity import compare_notation_fidelity
def xml(direction=None,symbol=None,beats="4",unit="4",second=False,attach_second=False):
    t=('<time'+(' symbol="'+symbol+'"' if symbol else '')+'><beats>'+beats+'</beats><beat-type>'+unit+'</beat-type></time>')
    arp='<notations><arpeggiate'+(' direction="'+direction+'"' if direction else '')+'/></notations>'
    def note(step,chord,mark):return '<note>'+('<chord/>' if chord else '')+'<pitch><step>'+step+'</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><staff>1</staff>'+(arp if mark else '')+'</note>'
    return '<score-partwise><part><measure><attributes><divisions>1</divisions>'+t+'</attributes>'+note("C",False,not attach_second)+(note("E",True,attach_second) if second else '')+'</measure></part></score-partwise>'
def test_identical_unspecified_direction_passes_declared_fields_only():
    r=compare_notation_fidelity(xml(),xml())
    assert r["status"]=="declared_notation_features_preserved" and not r["training_eligible"]
def test_explicit_up_not_assumed_equal_to_unspecified():
    r=compare_notation_fidelity(xml("up"),xml())
    assert r["status"].startswith("held") and not r["features"]["arpeggio_attachments"]["equal"]
def test_opposite_direction_is_held():
    assert compare_notation_fidelity(xml("up"),xml("down"))["status"].startswith("held")
def test_moving_mark_to_another_chord_pitch_is_held():
    r=compare_notation_fidelity(xml("up",second=True),xml("up",second=True,attach_second=True))
    assert not r["features"]["arpeggio_attachments"]["equal"]
def test_meter_display_symbol_loss_is_held_even_numeric_unchanged():
    r=compare_notation_fidelity(xml(symbol="common"),xml())
    assert not r["features"]["meter_events"]["equal"]
def test_cut_with_four_four_is_source_ambiguity_not_auto_two_two():
    a=xml(symbol="cut")
    r=compare_notation_fidelity(a,a)
    assert r["features"]["meter_events"]["equal"] and r["source_flags"]
    assert r["status"].startswith("held")
def test_equivalent_duration_fraction_does_not_erase_meter_numerator():
    r=compare_notation_fidelity(xml(beats="4",unit="4"),xml(beats="2",unit="2"))
    assert not r["features"]["meter_events"]["equal"]
def test_valid_cut_same_numeric_and_symbol_passes():
    a=xml(symbol="cut",beats="2",unit="2")
    assert compare_notation_fidelity(a,a)["status"]=="declared_notation_features_preserved"
