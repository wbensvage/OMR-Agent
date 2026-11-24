import pytest
from omr_agent.data.pdmx_reader_representation import quote_unique_primary_name,preservation,Held
ABC='X:1\nT:<|text|>\n%%score { 1 | 2 }\nK:C\nV:1 treble nm=<|text|> snm=<|text|>\nV:2 bass\nV:1\nC\nV:2\nC,\n'
def xml(adapted=False,pitch="C",staff=2):
 def note(voice,st):
  return f'<note><pitch><step>{pitch}</step><octave>4</octave></pitch><duration>2</duration><voice>{voice}</voice><staff>{st}</staff><type>quarter</type></note>'
 if adapted:return '<score-partwise><part id="P1"><measure number="1"><attributes><divisions>3</divisions><staves>2</staves></attributes>'+note(1,1)+'<backup><duration>2</duration></backup>'+note(2,staff)+'</measure></part></score-partwise>'
 return '<score-partwise>'+''.join('<part id="P'+str(i)+'"><measure number="1"><attributes><divisions>3</divisions></attributes>'+note(1,1)+'</measure></part>' for i in (1,2))+'</score-partwise>'
def test_exact_quote_only():
 r=quote_unique_primary_name(ABC)
 assert r["candidate"].replace('nm="<|text|>"','nm=<|text|>')==ABC
 assert 'T:<|text|>' in r["candidate"] and 'snm=<|text|>' in r["candidate"]
def test_two_names_refused():
 with pytest.raises(Held):quote_unique_primary_name(ABC.replace("V:2 bass","V:2 bass nm=<|text|>"))
def test_nonfirst_name_refused():
 with pytest.raises(Held):quote_unique_primary_name(ABC.replace("nm=<|text|> ","").replace("V:2 bass","V:2 bass nm=<|text|>"))
def test_duplicate_score_refused():
 with pytest.raises(Held):quote_unique_primary_name(ABC+"\n%%score { 1 | 2 }\n")
def test_fraction_staff_voice_occupancy_exact():
 r=preservation(xml(),xml(True),[["1"],["2"]])
 assert r["representation_preserved"] and r["before_events"]==2 and r["difference_added"]==0
def test_changed_pitch_stays_held():
 r=preservation(xml(),xml(True,pitch="D"),[["1"],["2"]])
 assert not r["representation_preserved"] and r["difference_added"]==2
def test_no_best_staff_reorder():
 r=preservation(xml(),xml(True,staff=1),[["1"],["2"]])
 assert not r["representation_preserved"]
