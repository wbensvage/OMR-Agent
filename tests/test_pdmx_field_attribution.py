from omr_agent.data.pdmx_field_attribution import attribute_differences
def xml(noteattrs="",children="",attrs=""):
    return '<score-partwise><part><measure><attributes><divisions>1</divisions>'+attrs+'</attributes><note '+noteattrs+'><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice>'+children+'</note></measure></part></score-partwise>'
def test_layout_is_separate_not_ignored():
    r=attribute_differences(xml('default-y="1"'),xml())
    assert not r["topics"]["note_layout_coordinates"]["equal"]
    assert not r["raw_field_report"]["all_compared_fields_equal"]
def test_visibility_is_not_layout():
    r=attribute_differences(xml('print-object="no"'),xml())
    assert not r["topics"]["note_visibility"]["equal"]
def test_fermata_not_discarded_as_layout():
    r=attribute_differences(xml(children="<notations><fermata/></notations>"),xml())
    assert not r["topics"]["musical_notation_and_ties"]["equal"]
def test_added_major_mode_is_explicit_difference():
    a=xml(attrs="<key><fifths>2</fifths></key>")
    b=xml(attrs="<key><fifths>2</fifths><mode>major</mode></key>")
    r=attribute_differences(a,b)
    assert r["topics"]["key_signature"]["equal"] and not r["topics"]["key_mode"]["equal"]
def test_stem_and_beam_distinct_from_musical_notation():
    r=attribute_differences(xml(children="<stem>up</stem><beam number='1'>begin</beam>"),xml())
    assert not r["topics"]["beaming_and_stems"]["equal"]
def test_barline_not_conflated_with_harmony():
    a=xml();b=a.replace("</measure>","<barline><bar-style>light-light</bar-style></barline></measure>")
    r=attribute_differences(a,b)
    assert not r["topics"]["barlines"]["equal"] and "harmony" not in r["topics"]
