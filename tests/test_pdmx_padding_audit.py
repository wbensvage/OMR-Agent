import pytest
from omr_agent.data.pdmx_padding_audit import classify_padding
def run(start="0",dur="1",**kw):
    args=dict(visible=False,measure_end="4",occupied=[]);args.update(kw)
    return classify_padding(start,dur,**args)
def test_unoccupied_voice_gap():
    assert run()["status"]=="candidate_implicit_voice_gap_padding"
def test_visible_mark_never_admitted_as_padding():
    assert run(visible=True)["status"]=="held_visible_symbol"
def test_overlap_with_source_note_or_rest():
    assert run(occupied=[("0","1")])["status"]=="held_overlap_source_voice_event"
def test_touching_endpoint_is_not_overlap():
    assert run("1","1",occupied=[("0","1")])["status"]=="candidate_implicit_voice_gap_padding"
def test_beyond_observed_measure_span():
    assert run("3","2")["status"]=="held_outside_observed_measure_span"
def test_zero_length_held():
    assert run(dur="0")["status"]=="held_outside_observed_measure_span"
def test_negative_start_held():
    assert run("-1","1")["status"]=="held_outside_observed_measure_span"
def test_fractional_overlap():
    assert run("1/3","1/3",occupied=[("1/2","1")])["status"]=="held_overlap_source_voice_event"
