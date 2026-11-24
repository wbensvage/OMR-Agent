import pytest
from omr_agent.rules.registry import REGISTRY
from omr_agent.data.pdmx_processor import process

@pytest.mark.parametrize("rid,body",[
    ("R21","w: keep !courtesy! literally\nC !courtesy! D"),
    ("S21","w: word)-literal\nC)- D"),
    ("S22","w: !8va)!)\nC !8va)!) D"),
    ("S24","w: !8va)!-\nC !8va)!- D"),
])
def test_rules_preserve_whole_lyric_fields(rid,body):
    changed,count=REGISTRY[rid].apply_body(body)
    assert changed.splitlines()[0]==body.splitlines()[0]
    assert count==1
def test_structural_piano_assumption_rejected_on_nonpiano():
    with pytest.raises(ValueError,match="Structural"):
        process("X:1\nK:C\nC|","source_nonpiano",True)
def test_clean_real_readers_keep_music_unchanged():
    text="X:1\nM:4/4\nL:1/4\nK:C\nC D E F|\n"
    r=process(text,"instrument_unconfirmed")
    assert r["C2"]==text
    assert not r["c2_changed"]
    assert r["reader_preserved"]
    assert not r["training_eligible"]
