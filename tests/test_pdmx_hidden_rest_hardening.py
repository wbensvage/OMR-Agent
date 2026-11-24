import pytest
from omr_agent.abc.tools import abc2xml
from omr_agent.abc.hidden_rest_spelling import propose_hidden_rest_spelling
from omr_agent.data.pdmx_hidden_rest_profile import validate_hidden_rest_contract,apply_hidden_rest_profile,classify_reader_messages
def hidden(n,staff):
 return '<note print-object="no"><rest/><duration>'+str(n)+'</duration><voice>1</voice><staff>'+str(staff)+'</staff></note>'
def xml(split,overlap):
 a=hidden(1,1)*2 if split else hidden(2,1)
 b=hidden(1,2)*2 if split else hidden(2,2)
 return '<score-partwise><part><measure><attributes><divisions>1</divisions></attributes>'+a+('<backup><duration>2</duration></backup>' if overlap else '')+b+'</measure></part></score-partwise>'
def test_cross_staff_logical_voice_hidden_overlap_rejected():
 r=validate_hidden_rest_contract(xml(False,True),xml(True,True))
 assert not r["ok"] and r["hidden_interval_union_equal"]
 assert any(x["kind"]=="hidden_hidden_logical_voice_cross_staff_overlap" for x in r["before_hidden"]["overlaps"])
def test_cross_staff_nonoverlapping_logical_voice_is_legal():
 r=validate_hidden_rest_contract(xml(False,False),xml(True,False))
 assert r["ok"] and not r["before_hidden"]["overlaps"]
@pytest.mark.parametrize("version",["v238","v245"])
def test_real_reader_junk_messages_are_music_errors(version):
 s="X:1\nM:4/4\nL:1/8\nK:C\nx5@ x3|\n";r=abc2xml(s,version,preserve_merged_rests=True)
 assert r.ok
 assert classify_reader_messages(r.messages)["music_token_errors"]
 assert apply_hidden_rest_profile(s)["status"]=="held_unsupported_music_syntax"
def test_junk_on_another_music_line_cannot_be_masked_by_valid_edit():
 s="X:1\nM:4/4\nL:1/8\nK:C\nx5 x3|\nx5@ x3|\n"
 r=apply_hidden_rest_profile(s)
 assert r["edits"] and r["proposal_text"]!=s
 assert r["output_text"]==s and r["status"]=="held_hidden_rest_contract"
 assert all(x["message_classification_before"]["music_token_errors"] for x in r["readers"].values())
def test_protected_at_text_comments_fields_not_junk():
 s='X:1\nT:mail@example.com\nM:4/4\nL:1/8\nK:C\n"keep @ x5"x5 x3| % @ comment\n'
 r=apply_hidden_rest_profile(s)
 assert r["status"]=="explicit_hidden_rest_contract_checked_development"
 assert '"keep @ x5"' in r["output_text"] and '% @ comment' in r["output_text"]
def test_known_metadata_and_layout_information_not_music_errors():
 r=classify_reader_messages(["-- skipped header: (field R)","-- skipped I-field: staffwidth 12cm","-- error in page format: margins"])
 assert not r["music_token_errors"] and len(r["non_music_information"])==3
