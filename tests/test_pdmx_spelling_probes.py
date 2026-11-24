from omr_agent.data.pdmx_spelling_probes import half_length_probe
def test_implicit_duration_preserved_algebraically():
    r=half_length_probe("c d e f|\n")
    assert r["equivalent"]=="c2/ d e f|\n" and r["expected_explicit"]=="c2/2 d e f|\n"
def test_explicit_duration_probe_and_negative():
    r=half_length_probe("c3 d|\n")
    assert r["equivalent"]=="c6/ d|\n" and r["duration_error"]=="c4 d|\n"
def test_fields_quotes_comments_and_lyrics_protected():
    s='T:c3\nw:c3\n"c3" d2 % e3\n'
    r=half_length_probe(s)
    assert r["line"]==3 and r["original_token"]=="d2"
def test_chord_notes_not_selected():
    assert half_length_probe("[ce]4 z4|\n") is None
def test_fractional_notes_not_partially_selected():
    assert half_length_probe("c3/2 d/2 z2|\n") is None

def test_octave_fraction_tokens_not_partially_selected():
    assert half_length_probe("c'/2 d,/2 z2|\n") is None
def test_octave_mark_is_kept_before_injected_length():
    r=half_length_probe("c' d'|\n")
    assert r["original_token"]=="c'" and r["equivalent"]=="c'2/ d'|\n"
def test_real_arpeggio_fraction_context_is_not_split():
    s=" e/g/c'/b/ c'/e'/c'/g/ c2 |\n"
    r=half_length_probe(s)
    assert r["original_token"]=="c2"
    assert r["equivalent"]==" e/g/c'/b/ c'/e'/c'/g/ c4/ |\n"
