import pytest
from omr_agent.data.pdmx_processor import process
ABC="X:1\nM:4/4\nL:1/8\nK:C\nV:1\nc3/ d/2 e3/ f/2 g4|\n"
def test_default_spelling_disabled():
    r=process(ABC,"instrument_unconfirmed")
    assert r["C1"]==ABC and r["spelling"]["status"]=="disabled"
def test_optin_spelling_updates_c1_with_field_report():
    r=process(ABC,"instrument_unconfirmed",enable_spelling=True)
    assert r["C1"]==ABC.replace("c3/","c3/2").replace("e3/","e3/2")
    assert r["spelling"]["status"]=="reader_checked_development"
    assert r["c1_changed"] and not r["training_eligible"] and not r["evaluation_eligible"]
    assert all(v["fields"]["all_compared_fields_equal"] for v in r["spelling"]["readers"].values())
def test_optin_is_idempotent():
    a=process(ABC,"source_nonpiano",enable_spelling=True)
    b=process(a["C1"],"source_nonpiano",enable_spelling=True)
    assert b["C1"]==a["C1"] and b["spelling"]["status"]=="unchanged"
def test_reader_difference_holds_proposal(monkeypatch):
    import omr_agent.data.pdmx_field_compare as fields
    monkeypatch.setattr(fields,"compare",lambda *args:dict(all_compared_fields_equal=False))
    r=process(ABC,"instrument_unconfirmed",enable_spelling=True)
    assert r["C1"]==ABC and r["spelling"]["status"]=="held"
    assert any(p["rule"]=="F01" for p in r["proposals"])
def test_lyrics_and_text_retained():
    s=ABC+'w:c3/ literal\n'
    r=process(s,"source_nonpiano",enable_spelling=True)
    assert r["C1"].endswith("w:c3/ literal\n")

def test_crlf_only_is_not_counted_as_spelling_change():
    s=ABC.replace("\n","\r\n")
    r=process(s,"instrument_unconfirmed")
    assert r["C0"]==s and r["C1"]==ABC
    assert not r["c1_changed"] and r["spelling"]["status"]=="disabled"
def test_optin_crlf_reports_actual_spelling_change():
    r=process(ABC.replace("\n","\r\n"),"instrument_unconfirmed",enable_spelling=True)
    assert r["c1_changed"] and "\r" not in r["C1"]
def test_implementation_manifest_includes_both_readers_and_field_guard():
    import hashlib
    from pathlib import Path
    from omr_agent.data.pdmx_processor import implementation_manifest
    r=implementation_manifest()
    assert "abc2xml_v238" in r and "abc2xml_v245" in r
    assert "src/omr_agent/data/pdmx_field_compare.py" in r
    assert all(v["sha256"]==hashlib.sha256(Path(v["path"]).read_bytes()).hexdigest() for v in r.values())
