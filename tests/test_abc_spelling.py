import pytest
from omr_agent.abc.spelling import explicit_half_lengths
@pytest.mark.parametrize("a,b",[("c3/","c3/2"),("^c'3/","^c'3/2"),("z5/","z5/2"),("[ce]3/","[ce]3/2")])
def test_valid_half_length_explicit(a,b):
    assert explicit_half_lengths(a+"\n")[0]==b+"\n"
@pytest.mark.parametrize("s",["c3//","c3/2","c/16/","Z3/","T:c3/\n","w:c3/\n",'"c3/" c2\n','!c3/! c2\n',"[Q:c3/] c2\n",'{c3/} d2\n','"unclosed c3/\n'])
def test_unsupported_or_protected_input_unchanged(s):
    assert explicit_half_lengths(s)==(s,[])
def test_idempotence_and_beam_whitespace_preserved():
    s="c3/  d/2\t e3/\r\n";a,_=explicit_half_lengths(s)
    assert a=="c3/2  d/2\t e3/2\r\n"
    assert explicit_half_lengths(a)==(a,[])
def test_two_readers_preserve_all_compared_fields():
    from omr_agent.abc.tools import abc2xml
    from omr_agent.data.pdmx_field_compare import compare
    s="X:1\nM:4/4\nL:1/8\nK:C\nV:1\nc3/ d/2 e3/ f/2 g4|\n"
    a,_=explicit_half_lengths(s)
    for version in ("v238","v245"):
        x,y=abc2xml(s,version),abc2xml(a,version)
        assert x.ok and y.ok
        assert compare(x.output,y.output)["all_compared_fields_equal"]

def test_chord_half_length_keeps_both_reader_fields():
    from omr_agent.abc.tools import abc2xml
    from omr_agent.data.pdmx_field_compare import compare
    s="X:1\nM:4/4\nL:1/8\nK:C\nV:1\n[ce]3/ [df]/2 [eg]3/ [fa]/2 [gb]4|\n"
    out,edits=explicit_half_lengths(s)
    assert len(edits)==2
    for version in ("v238","v245"):
        a,b=abc2xml(s,version),abc2xml(out,version)
        assert a.ok and b.ok
        assert compare(a.output,b.output)["all_compared_fields_equal"]
