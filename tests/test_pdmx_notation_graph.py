from omr_agent.data.pdmx_notation_graph import compare_notation_graphs
def xml(number="1",stop=1,closed=True,font=False):
    notes=[]
    for i,step in enumerate(["C","D","E"]):
        mark=('<slur number="'+number+'" type="start"/>') if i==0 else ""
        if closed and i==stop:mark+='<slur number="'+number+'" type="stop"/>'
        notes.append('<note><pitch><step>'+step+'</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice><notations>'+mark+'</notations></note>')
    return '<score-partwise><part><measure><attributes><divisions>1</divisions></attributes>'+''.join(notes)+'</measure></part></score-partwise>'
def test_renumbered_slur_same_endpoints():
    r=compare_notation_graphs(xml("1"),xml("2"))
    assert r["features"]["edges"]["equal"] and r["all_edges_complete"]
def test_moved_endpoint_is_not_renumbering():
    assert not compare_notation_graphs(xml(stop=1),xml(stop=2))["features"]["edges"]["equal"]
def test_orphan_slur_stop_held():
    b=xml().replace('<slur number="1" type="start"/>',"")
    assert not compare_notation_graphs(xml(),b)["all_edges_complete"]
def test_open_slur_not_deleted():
    assert not compare_notation_graphs(xml(),xml(closed=False))["all_edges_complete"]
def test_fingering_font_not_content_loss():
    a=xml().replace("<notations>","<notations><technical><fingering font-size='8'>2</fingering></technical>",1)
    b=a.replace(" font-size='8'","")
    r=compare_notation_graphs(a,b)
    assert r["features"]["fingerings"]["equal"] and not r["features"]["layout"]["equal"]
def test_arpeggio_direction_difference_preserved():
    a=xml().replace("<notations>","<notations><arpeggiate direction='up'/>",1);b=a.replace(" direction='up'","")
    assert not compare_notation_graphs(a,b)["features"]["arpeggio_groups"]["equal"]
