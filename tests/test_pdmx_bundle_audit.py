import copy,pytest
from omr_agent.data.pdmx_bundle_audit import audit_bundle_rows
def quality(sid="a",cid="c",route="piano_quality_review_pending"):
    return dict(sample_id=sid,near_candidate_component_id=cid,route=route,source_notation_quality={"tie_review_required":True})
def test_unknown_source_fails_closed():
    with pytest.raises(ValueError,match="missing"):audit_bundle_rows([{"sample_id":"z"}],[quality()])
def test_duplicate_quality_rejected():
    with pytest.raises(ValueError,match="Duplicate"):audit_bundle_rows([], [quality(),quality()])
def test_duplicate_bundle_rejected():
    with pytest.raises(ValueError,match="Duplicate"):audit_bundle_rows([{"sample_id":"a"}]*2,[quality()])
def test_quarantine_visible_and_eligibility_false():
    r=audit_bundle_rows([{"sample_id":"a","training_eligible":True}],[quality(route="quarantine_pending_overlap_review")])[0]
    assert r["overlap_quarantine"] and not r["training_eligible"] and not r["evaluation_eligible"]
def test_related_bundle_members_reported():
    r=audit_bundle_rows([{"sample_id":"a"},{"sample_id":"b"}],[quality(),quality("b")])
    assert r[0]["same_bundle_candidate_related_ids"]==["b"]
def test_input_evidence_not_mutated():
    q=[quality()];before=copy.deepcopy(q);r=audit_bundle_rows([{"sample_id":"a"}],q)
    r[0]["source_notation_quality"]["tie_review_required"]=False
    assert q==before

def test_gold_isolation_metadata_visible_without_granting_acceptance():
    q=quality();q["gold_content_isolation"]={"status":"candidate_quarantine","gold_splits":["test"]}
    r=audit_bundle_rows([{"sample_id":"a"}],[q])[0]
    assert r["gold_content_isolation"]["gold_splits"]==["test"]
    assert not r["training_eligible"]
    r["gold_content_isolation"]["gold_splits"].append("dev")
    assert q["gold_content_isolation"]["gold_splits"]==["test"]
def test_missing_gold_isolation_not_reported_as_clear():
    r=audit_bundle_rows([{"sample_id":"a"}],[quality()])[0]
    assert r["gold_content_isolation"]["status"]=="not_assessed"

def test_development_exposure_is_copied_into_overlay():
    q=quality();q["development_exposure"]={"status":"observed_or_candidate_associated","reasons":["fixed32"]}
    r=audit_bundle_rows([{"sample_id":"a"}],[q])[0]
    assert r["development_exposure"]["reasons"]==["fixed32"]
    assert not r["evaluation_eligible"]
def test_external_holdout_is_visible_without_identity_acceptance():
    q=quality();q["external_benchmark_isolation"]={"status":"candidate_quarantine","official_splits":["test"],"identity_certified":False}
    r=audit_bundle_rows([{"sample_id":"a"}],[q])[0]
    assert r["external_benchmark_isolation"]["official_splits"]==["test"]
    assert not r["training_eligible"]
