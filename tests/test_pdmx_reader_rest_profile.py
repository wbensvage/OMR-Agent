import pytest
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx import xml_root
from omr_agent.data.pdmx_field_compare import compare
def xml(text,v,**kw):
    result=abc2xml(text,v,**kw)
    assert result.ok, result.messages
    return result.output
def count_rests(text):
    return len(xml_root(text).findall(".//note/rest"))
@pytest.mark.parametrize("version",["v238","v245"])
def test_secondary_rest_only_measure_is_retained_explicitly(version):
    text="X:1\n%%score (1 2)\nM:4/4\nL:1/4\nK:C\nV:1\nC4 | D4 |]\nV:2\nz4 | E4 |]\n"
    default=xml(text,version);kept=xml(text,version,preserve_merged_rests=True)
    assert count_rests(default)==0
    assert count_rests(kept)==1
    assert compare(default,kept)["fields"]["pitched_events"]["equal"]
@pytest.mark.parametrize("version",["v238","v245"])
def test_grand_staff_empty_measures_retained(version):
    text="X:1\n%%score {1 | 2}\nM:4/4\nL:1/4\nK:C\nV:1 treble\nC4 | D4 |]\nV:2 bass\nz4 | z4 |]\n"
    kept=xml(text,version,preserve_merged_rests=True)
    assert count_rests(kept)==2
@pytest.mark.parametrize("version",["v238","v245"])
def test_hidden_rest_visibility_retained(version):
    text="X:1\n%%score (1 2)\nM:4/4\nL:1/4\nK:C\nV:1\nC4 | D4 |]\nV:2\nx4 | E4 |]\n"
    kept=xml(text,version,preserve_merged_rests=True)
    notes=[n for n in xml_root(kept).findall(".//note") if n.find("rest") is not None]
    assert len(notes)==1 and notes[0].get("print-object")=="no"
@pytest.mark.parametrize("version",["v238","v245"])
def test_default_and_explicit_false_remain_identical(version):
    text="X:1\n%%score (1 2)\nM:4/4\nL:1/4\nK:C\nV:1\nC4 |]\nV:2\nz4 |]\n"
    assert xml(text,version)==xml(text,version,preserve_merged_rests=False)
def test_truthy_nonboolean_rejected():
    with pytest.raises(ValueError):abc2xml("K:C\nC\n",preserve_merged_rests="yes")
