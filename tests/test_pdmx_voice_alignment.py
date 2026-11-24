from omr_agent.data.pdmx_voice_alignment import compare_voice_labels
def xml(voices):
    body=""
    for i,(voice,pitches) in enumerate(voices):
        if i:body+='<backup><duration>'+str(len(voices[i-1][1]))+'</duration></backup>'
        for pitch in pitches:
            body+='<note><pitch><step>'+pitch+'</step><octave>4</octave></pitch><duration>1</duration><voice>'+str(voice)+'</voice></note>'
    return '<score-partwise><part><measure><attributes><divisions>1</divisions></attributes>'+body+'</measure></part></score-partwise>'
def test_identity():
    a=xml([(1,["C","D"])])
    assert compare_voice_labels(a,a)["status"]=="voice_labels_already_equal"
def test_consistent_rename():
    r=compare_voice_labels(xml([(1,["C","D"])]),xml([(5,["C","D"])]))
    assert r["status"]=="exact_pitched_voice_label_bijection" and r["mapping"][0]["candidate_voice"]=="5"
def test_merge_is_not_rename():
    a=xml([(1,["C"]),(2,["E"])])
    b=a.replace("<voice>2</voice>","<voice>1</voice>")
    r=compare_voice_labels(a,b)
    assert r["total_pitched_events_equal"] and r["status"]=="held_voice_identity_unresolved"
def test_voice_swap_over_time_is_not_rename():
    r=compare_voice_labels(xml([(1,["C","D"]),(2,["E","F"])]),xml([(5,["C","F"]),(6,["E","D"])]))
    assert r["total_pitched_events_equal"] and r["status"]=="held_voice_identity_unresolved"
def test_ambiguous_identical_voices():
    r=compare_voice_labels(xml([(1,["C"]),(2,["C"])]),xml([(5,["C"]),(6,["C"])]))
    assert r["status"]=="held_voice_identity_unresolved"
def test_missing_note_not_renaming():
    r=compare_voice_labels(xml([(1,["C","D"])]),xml([(5,["C"])]))
    assert r["status"]=="held_pitched_event_difference"
