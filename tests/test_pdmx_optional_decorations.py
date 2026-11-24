import pytest
from omr_agent.data.pdmx_processor import process
ABC="X:1\nM:4/4\nL:1/4\nK:C\nV:1\n!accent!C D E F|\n"
def test_alias_default_disabled():
    r=process(ABC,"source_nonpiano")
    assert r["C1"]==ABC and r["decoration_spelling"]["status"]=="disabled"
def test_explicit_alias_guarded_and_recorded():
    r=process(ABC,"source_nonpiano",enable_decoration_aliases=True)
    assert r["C1"]==ABC.replace("!accent!","!>!")
    assert r["decoration_spelling"]["status"]=="reader_checked_development"
    assert r["spelling"]["status"]=="disabled"
    assert r["profile"].endswith("-F02-optin")
    assert not r["training_eligible"] and not r["evaluation_eligible"]
def test_alias_rejection_keeps_proposal(monkeypatch):
    import omr_agent.data.pdmx_field_compare as fields
    monkeypatch.setattr(fields,"compare",lambda *args:dict(all_compared_fields_equal=False))
    r=process(ABC,"source_nonpiano",enable_decoration_aliases=True)
    assert r["C1"]==ABC and r["decoration_spelling"]["status"]=="held"
    assert any(p["rule"]=="F02" for p in r["proposals"])
def test_no_piano_decoration_deletion():
    s=ABC.replace("!accent!","!breath!!1!!stemless!")
    r=process(s,"source_nonpiano",enable_decoration_aliases=True)
    assert r["C1"]==s
def test_f01_and_f02_independently_compose():
    s="X:1\nM:4/4\nL:1/8\nK:C\nV:1\n!accent!c3/ d/2 e3/ f/2 g4|\n"
    r=process(s,"source_nonpiano",enable_spelling=True,enable_decoration_aliases=True)
    assert "!>!c3/2" in r["C1"] and "e3/2" in r["C1"]
    assert r["reader_preserved"]
