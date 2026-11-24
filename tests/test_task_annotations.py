import pytest
from omr_agent.abc.task_annotations import propose_task_annotations

def test_default_identity():
    text="X:1\nK:C\n!1!C !5!D |\n"
    assert propose_task_annotations(text)==(text,[])

def test_fingering_only():
    text="X:1\nK:C\n!0!C !1!D !5!E !6!F !breath!G !fermata!A |[1 B :|[2 c (3def\n"
    result, edits=propose_task_annotations(text,remove_fingerings=True)
    assert result=="X:1\nK:C\nC D E !6!F !breath!G !fermata!A |[1 B :|[2 c (3def\n"
    assert len(edits)==3

@pytest.mark.parametrize("line",[
    'w:!1! lyrics\n', 'T:!1! title\n', '"^1" !1!C % !2!\n',
    '[I:info !2!] !1!C\n', '!1!C "unfinished\n', '!1!C !unfinished\n'])
def test_protected_contexts(line):
    output, edits=propose_task_annotations(line,remove_fingerings=True)
    if line.startswith(('"^1"','[I:')):
        assert output==line.replace("!1!C","C")
        assert len(edits)==1
    else:
        assert output==line
        assert not edits

@pytest.mark.parametrize("macro",["U:1=!accent!\n","[U:1=!accent!]"])
def test_digit_macro_entire_file_held(macro):
    text="X:1\n"+macro+"\nK:C\n!1!C !2!D\n"
    assert propose_task_annotations(text,remove_fingerings=True)==(text,[])

def test_does_not_remove_section_or_structural_numbers():
    text='P:ABAC\nK:C\n"^1" C2 [1 D2 :| [2 E2 | (3cde !segno!f !D.C.!g\n'
    assert propose_task_annotations(text,remove_fingerings=True)==(text,[])

def test_no_cross_decoration_partial_match():
    text="K:C\n!custom 1!C !2!D\n"
    result,edits=propose_task_annotations(text,remove_fingerings=True)
    assert result=="K:C\n!custom 1!C D\n"
    assert len(edits)==1
