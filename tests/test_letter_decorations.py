
import pytest
from omr_agent.abc.letter_decorations import propose_letter_decorations
@pytest.mark.parametrize("a,b",[("HC","!fermata!C"),("PC","!uppermordent!C"),("MC","!lowermordent!C"),("SC","!segno!C"),("LC","!emphasis!C"),("uC","!upbow!C"),("vC","!downbow!C")])
def test_explicit_letter_spelling(a,b):
    assert propose_letter_decorations(a+"\n",include_segno=True)[0]==b+"\n"
def test_trill_prefix_kept():
    assert propose_letter_decorations("THC|\n")[0]=="T!fermata!C|\n"
def test_header_lyrics_text_inline_comments_protected():
    s='M:4/4\nL:1/8\nw: HC\n"HC" [I:HC] C % HC\n'
    assert propose_letter_decorations(s)==(s,[])
def test_named_decoration_not_recursively_rewritten():
    s="!8va(!C !fermata!D|\n"
    assert propose_letter_decorations(s)==(s,[])
def test_idempotence():
    once,_=propose_letter_decorations("HC|\n")
    assert propose_letter_decorations(once)==(once,[])
def test_unmatched_context_held():
    s='HC "!broken\n'
    assert propose_letter_decorations(s)==(s,[])

def test_segno_is_held_by_default_not_deleted():
    assert propose_letter_decorations("SC|\n")==("SC|\n",[])
def test_redefined_header_letter_is_never_expanded():
    s="U:H=!tenuto!\nHC|\n"
    assert propose_letter_decorations(s)==(s,[])
def test_inline_redefinition_conservatively_blocks_symbol_everywhere():
    s="HC| [U:H=!tenuto!] HC|\n"
    assert propose_letter_decorations(s)==(s,[])
def test_redefinition_does_not_block_other_letters():
    s="U:H=!tenuto!\nHC PC|\n"
    assert propose_letter_decorations(s)[0]=="U:H=!tenuto!\nHC !uppermordent!C|\n"
