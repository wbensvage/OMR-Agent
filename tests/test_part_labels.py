from omr_agent.abc.part_labels import quote_part_labels
def test_bare_mask_label_is_quoted_without_changing_literal():
    out,edits=quote_part_labels("V:1 treble nm=<|text|> snm=Pno.\n")
    assert out=='V:1 treble nm="<|text|>" snm="Pno."\n'
    assert len(edits)==2
def test_quoted_content_is_protected():
    s='V:1 nm="Piano nm=inside"\n'
    assert quote_part_labels(s)==(s,[])
def test_comments_and_lyrics_are_protected():
    s="V:1 nm=Piano % nm=comment\nw: nm=lyric\n"
    out,edits=quote_part_labels(s)
    assert out=='V:1 nm="Piano" % nm=comment\nw: nm=lyric\n'
    assert len(edits)==1
def test_no_reformatting_when_no_change():
    s="X:1\r\nV:1 treble\r\n C D E F |\r\n"
    assert quote_part_labels(s)==(s,[])
def test_idempotence():
    once,_=quote_part_labels("V:1 nm=Flute\n")
    assert quote_part_labels(once)==(once,[])
def test_ambiguous_escapes_are_not_reinterpreted():
    s="V:1 nm=Foo\\Bar\n"
    assert quote_part_labels(s)==(s,[])

def test_partial_quoted_token_never_rewritten():
    s='V:1 nm=Foo"bar"\n'
    assert quote_part_labels(s)==(s,[])
def test_unclosed_quote_holds_entire_voice_line():
    s='V:1 nm="Piano snm=inside\n'
    assert quote_part_labels(s)==(s,[])
def test_percent_in_quoted_label_is_not_comment():
    s='V:1 nm="A % B" snm=Pno.\n'
    out,edits=quote_part_labels(s)
    assert out=='V:1 nm="A % B" snm="Pno."\n' and len(edits)==1
def test_escaped_quotes_do_not_expose_label_content():
    s='V:1 nm="A \\"nm=inside\\" B" snm=Pno.\n'
    out,edits=quote_part_labels(s)
    assert 'nm=inside' in out and len(edits)==1 and edits[0]["field"]=="snm"
def test_comment_quotes_do_not_make_valid_label_unclosed():
    s='V:1 nm=Piano % a dangling " quote\n'
    out,edits=quote_part_labels(s)
    assert out=='V:1 nm="Piano" % a dangling " quote\n' and len(edits)==1
