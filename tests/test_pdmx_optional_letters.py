from omr_agent.data.pdmx_processor import process
ABC="X:1\nM:4/4\nL:1/4\nK:C\nV:1\nHC D E F|\n"
def test_default_off():
    r=process(ABC,"source_nonpiano")
    assert r["C1"]==ABC and r["letter_spelling"]["status"]=="disabled"
def test_no_renderer_root_is_held_not_accepted():
    r=process(ABC,"source_nonpiano",enable_letter_decorations=True)
    assert r["C1"]==ABC and r["letter_spelling"]["status"]=="held_renderer_validation_required"
    assert any(p["rule"]=="F03" for p in r["proposals"])
def test_actual_renderer_guard_accepts_simple_fermata(tmp_path):
    r=process(ABC,"source_nonpiano",enable_letter_decorations=True,render_validation_root=tmp_path)
    assert r["C1"]==ABC.replace("HC","!fermata!C")
    assert r["letter_spelling"]["status"]=="reader_and_drawing_checked_development"
    assert not r["training_eligible"] and not r["evaluation_eligible"]
def test_segno_stays_literal():
    s=ABC.replace("HC","SC")
    assert process(s,"source_nonpiano",enable_letter_decorations=True)["C1"]==s
def test_custom_U_not_expanded():
    s=ABC.replace("V:1\n","U:H=!tenuto!\nV:1\n")
    assert process(s,"source_nonpiano",enable_letter_decorations=True)["C1"]==s
def test_failed_drawing_check_holds(monkeypatch,tmp_path):
    import omr_agent.data.pdmx_render_gate as gate
    monkeypatch.setattr(gate,"validate_drawing",lambda *args:dict(ok=False,reason="different"))
    r=process(ABC,"source_nonpiano",enable_letter_decorations=True,render_validation_root=tmp_path)
    assert r["C1"]==ABC and r["letter_spelling"]["status"]=="held_renderer_or_drawing_difference"
