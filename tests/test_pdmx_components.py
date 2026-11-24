import pytest
from omr_agent.data.pdmx_components import build_components,reasons_for_component
def test_transitive_union_across_different_evidence():
    c=build_components(["a","b","c","d"],[["a","b"],["b","c"]])
    assert sorted(sorted(r["members"]) for r in c)==[["a","b","c"],["d"]]
def test_stable_order_independent_components():
    assert build_components(["b","a"],[["b","a"]])==build_components(["a","b"],[["a","b"]])
def test_suspect_or_exposed_member_marks_entire_component():
    c=build_components(["a","b"],[["a","b"]])[0]
    assert reasons_for_component(c["members"],{"gold_candidate":{"b"}})=={"gold_candidate":["b"]}
def test_unknown_member_rejected():
    with pytest.raises(ValueError):build_components(["a"],[["a","outside"]])
def test_duplicate_ids_rejected():
    with pytest.raises(ValueError):build_components(["a","a"],[])
