import pytest
from omr_agent.abc.decorations import propose_decoration_aliases
@pytest.mark.parametrize("a,b",[("!accent!","!>!"),("!^!","!marcato!"),("!arpe!","!arpeggio!")])
def test_named_alias_profile(a,b):
    assert propose_decoration_aliases(a+"C|\n")[0]==b+"C|\n"
def test_source_text_lyrics_and_inline_fields_protected():
    s='T:!accent!\nw:!accent!\n"say !accent!" [I:!accent!] C % !accent!\n'
    assert propose_decoration_aliases(s)==(s,[])
def test_nonpiano_breath_and_engraving_not_dropped():
    s="!breath!!1!!stemless!!courtesy!C|\n"
    assert propose_decoration_aliases(s)==(s,[])
def test_unclosed_quote_and_decoration_held():
    assert propose_decoration_aliases('C "!accent!\n')[1]==[]
    assert propose_decoration_aliases("!accent!C !dangling\n")[1]==[]
def test_idempotence():
    a,_=propose_decoration_aliases("!accent!C|\n")
    assert propose_decoration_aliases(a)==(a,[])

def test_actual_multiline_fields_protected_and_music_alias_changes():
    s="T:!accent!\nw:!accent!\n!accent!C|\n"
    out,edits=propose_decoration_aliases(s)
    assert out=="T:!accent!\nw:!accent!\n!>!C|\n"
    assert len(edits)==1 and edits[0]["line"]==3
