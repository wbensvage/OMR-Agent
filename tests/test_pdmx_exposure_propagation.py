import pytest,copy
from omr_agent.data.pdmx_exposure import propagate_development_exposure
def rows():
    return [dict(sample_id=s,near_candidate_component_id=c,route="piano_quality_review_pending",training_eligible=False,evaluation_eligible=False) for s,c in (("a","1"),("b","1"),("c","2"))]
def test_associated_component_quarantined_and_original_unchanged():
    source=rows();before=copy.deepcopy(source);out=propagate_development_exposure(source,{"a"},"page_development")
    assert source==before
    assert [r["route"] for r in out]==["quarantine_pending_overlap_review","quarantine_pending_overlap_review","piano_quality_review_pending"]
    assert out[0]["development_exposure"]["direct_reasons"]==["page_development"]
def test_unknown_observed_rejected():
    with pytest.raises(ValueError,match="Unknown"):propagate_development_exposure(rows(),{"x"},"dev")
def test_duplicate_rows_rejected():
    r=rows()
    with pytest.raises(ValueError,match="Duplicate"):propagate_development_exposure(r+r[:1],{"a"},"dev")
def test_prior_reasons_retained_idempotent():
    a=propagate_development_exposure(rows(),{"a"},"old")
    b=propagate_development_exposure(a,{"b"},"new")
    assert b[0]["development_exposure"]["reasons"]==["new","old"]
    assert propagate_development_exposure(b,{"b"},"new")==b
def test_empty_reason_rejected():
    with pytest.raises(ValueError,match="Missing"):propagate_development_exposure(rows(),{"a"},"")
