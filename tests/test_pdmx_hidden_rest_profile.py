import pytest
from omr_agent.abc.hidden_rest_spelling import propose_hidden_rest_spelling
from omr_agent.data.pdmx_hidden_rest_profile import apply_hidden_rest_profile,validate_hidden_rest_contract
from omr_agent.abc.tools import abc2xml
ABC="X:1\n%%score (1 2)\nM:4/4\nL:1/8\nK:C\nV:1\nC8|\nV:2\nx5 x3|\n"
def xml(text,v="v238"):
 r=abc2xml(text,v,preserve_merged_rests=True);assert r.ok;return r.output
def test_exact_decomposition_and_idempotence():
 c,e,s=propose_hidden_rest_spelling(ABC)
 assert "x4 x x3" in c and all(x["exact_sum"] for x in e)
 assert propose_hidden_rest_spelling(c)[0]==c and not propose_hidden_rest_spelling(c)[1]
def test_fields_lyrics_quotes_comments_decos_chords_graces_visible_rests():
 text='X:1\nL:1/8\nK:C\n"keep x5" !x5! [Cx5] {x5} z5 x3 | %x5\nw: x5 words\n'
 assert propose_hidden_rest_spelling(text)[0]==text
def test_tuples_nondyadic_missing_unit_and_unknown_syntax_held():
 for text in ("X:1\nL:1/8\nK:C\n(3x5x5x5|\n","X:1\nL:1/8\nK:C\nx385/48 x5/0|\n","X:1\nK:C\nx5|\n",'X:1\nL:1/8\nK:C\n"open x5\n'):
  assert propose_hidden_rest_spelling(text)[0]==text
def test_inline_field_not_moved_and_duration_preserved():
 text="X:1\nL:1/8\nK:C\nx5[K:bass]x9/2|\n";c,e,_=propose_hidden_rest_spelling(text)
 assert "[K:bass]" in c and len(e)==2 and c.index("[K:bass]")>c.index("x4 x")
@pytest.mark.parametrize("version",["v238","v245"])
def test_real_reader_positive_contract(version):
 candidate=propose_hidden_rest_spelling(ABC)[0];r=validate_hidden_rest_contract(xml(ABC,version),xml(candidate,version))
 assert r["ok"] and r["hidden_rest_token_count_changed"] and r["hidden_interval_union_equal"]
def test_visible_rest_and_visibility_damage_rejected():
 before=xml(ABC)
 assert not validate_hidden_rest_contract(before,xml(ABC.replace("x5","z5")))["ok"]
def test_wrong_duration_and_moved_voice_or_clef_rejected():
 before=xml(ABC)
 for after in (ABC.replace("x5","x4 x2"),ABC.replace("V:2\nx5","V:3\nx5"),ABC.replace("C8|","[K:bass]C8|")):
  assert not validate_hidden_rest_contract(before,xml(after))["ok"]
def test_extra_overlapping_hidden_rest_rejected():
 a='<score-partwise><part><measure><attributes><divisions>1</divisions></attributes><note print-object="no"><rest/><duration>2</duration><voice>1</voice></note></measure></part></score-partwise>'
 b=a.replace("</measure>","<backup><duration>1</duration></backup><note print-object=\"no\"><rest/><duration>1</duration><voice>1</voice></note></measure>")
 assert not validate_hidden_rest_contract(a,b)["ok"]
def test_hidden_rest_unknown_annotation_rejected():
 a=xml(ABC);b=a.replace("<rest />","<rest /><notations><fermata/></notations>",1)
 assert not validate_hidden_rest_contract(a,b)["ok"]
def test_real_profile_remains_explicit_and_nonformal():
 r=apply_hidden_rest_profile(ABC)
 assert r["status"]=="explicit_hidden_rest_contract_checked_development" and r["output_text"]!=ABC
 assert not r["training_eligible"] and not r["evaluation_eligible"]
