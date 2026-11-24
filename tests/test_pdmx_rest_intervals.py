import pytest
from omr_agent.data.pdmx_rest_intervals import interval_union,compare_rest_sequences
def r(at,duration,visible=True):
    return dict(part=0,staff="1",voice="1",measure=0,onset=str(at),duration=str(duration),visible=visible)
def test_adjacent_split_preserves_coverage_not_tokens():
    x=compare_rest_sequences([r(0,2)],[r(0,1),r(1,1)])
    assert x["all_interval_coverage_equal"] and not x["all_rest_sequences_equal"]
def test_missing_gap_detected():
    x=compare_rest_sequences([r(0,2)],[r(0,1)])
    assert not x["all_interval_coverage_equal"]
def test_invisible_is_not_visible():
    x=compare_rest_sequences([r(0,1)],[r(0,1,False)])
    assert x["all_interval_coverage_equal"] and not x["all_visible_coverage_equal"]
    assert not x["all_invisible_coverage_equal"]
def test_overlapping_events_not_hidden_by_union():
    x=compare_rest_sequences([r(0,2)],[r(0,2),r(1,1)])
    assert x["all_interval_coverage_equal"] and x["any_overlap"]
def test_fractional_exactness():
    assert interval_union([("0","1/3"),("1/3","2/3")])[0]==[["0","2/3"]]
def test_invalid_intervals_rejected():
    with pytest.raises(ValueError):interval_union([("1","0")])
