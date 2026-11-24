from omr_agent.data.pdmx_notation_fidelity_context import context_features,compare_notation_context
def note(step="C",staff="1",chord=False,arp=""):
 return "<note>"+("<chord/>" if chord else "")+"<pitch><step>"+step+"</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice><staff>"+staff+"</staff>"+("<notations>"+arp+"</notations>" if arp else "")+"</note>"
def score(body):return "<score-partwise><part>"+body+"</part></score-partwise>"
A="<attributes><divisions>1</divisions><key><fifths>2</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time></attributes>"
def test_inherited_context_does_not_reset_between_measures():
 a=score("<measure>"+A+note()+"</measure><measure>"+note("D")+"</measure>")
 f=context_features(a)
 assert not f["context_or_group_flags"]
 assert len(f["raw_declarations"])==2 and sum(f["effective_note_contexts"].values())==2
def test_staff_specific_key_change_does_not_replace_other_staff():
 a=score("<measure>"+A+"<attributes><key number='2'><fifths>-1</fifths></key></attributes>"+note(staff="1")+note(staff="2")+"</measure>")
 import json
 rows=[json.loads(k) for k in context_features(a)["effective_note_contexts"]]
 assert next(r for r in rows if r["ref"]["staff"]=="1")["effective_key"][3][0][2]=="2"
 assert next(r for r in rows if r["ref"]["staff"]=="2")["effective_key"][3][0][2]=="-1"
def test_missing_context_is_explicit_not_assumed_c_major_four_four():
 f=context_features(score("<measure>"+note()+"</measure>"))
 assert {r["kind"] for r in f["context_or_group_flags"]}=={"unresolved_inherited_key","unresolved_inherited_meter"}
def test_added_major_mode_remains_difference():
 a=score("<measure>"+A+note()+"</measure>")
 b=a.replace("</fifths>","</fifths><mode>major</mode>")
 assert not compare_notation_context(a,b)["features"]["effective_note_contexts"]["equal"]
def test_cross_staff_group_number_change_is_not_erased():
 a=score("<measure>"+A+note(staff="1",arp="<arpeggiate number='1'/>")+"<backup><duration>1</duration></backup>"+note(staff="2",arp="<arpeggiate number='1'/>")+"</measure>")
 b=a.replace("<staff>2</staff><notations><arpeggiate number='1'/>","<staff>2</staff><notations><arpeggiate number='2'/>")
 r=compare_notation_context(a,b)
 assert not r["features"]["arpeggio_group_membership"]["equal"]
 assert any(f["kind"].startswith("cross_staff") for f in r["source_flags"])
def test_rzy_like_chord_attachment_collapse_is_not_called_total_arp_loss():
 a=score("<measure>"+A+note("C",arp="<arpeggiate/>")+note("E",chord=True,arp="<arpeggiate/>")+"</measure>")
 b=score("<measure>"+A+note("C",arp="<arpeggiate/>")+note("E",chord=True)+"</measure>")
 r=compare_notation_context(a,b)
 assert len(r["source_raw_arpeggios"])==2 and len(r["candidate_raw_arpeggios"])==1
 assert not r["features"]["arpeggio_group_membership"]["equal"]
 assert not r["apply_to_existing_frozen_batch"]
