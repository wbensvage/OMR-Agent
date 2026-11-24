"""Read-only quality overlay for immutable development bundles.
No source/package metadata is edited and no formal use is authorized.
"""
import collections,copy
def audit_bundle_rows(rows,quality_rows):
    rows=list(rows);quality_rows=list(quality_rows)
    source={r["sample_id"]:r for r in quality_rows}
    if len(source)!=len(quality_rows):raise ValueError("Duplicate quality ID")
    ids=[r["sample_id"] for r in rows]
    if len(set(ids))!=len(ids):raise ValueError("Duplicate bundle ID")
    groups=collections.defaultdict(list)
    for sid in ids:
        if sid not in source:raise ValueError("Bundle source missing from quality manifest")
        groups[source[sid]["near_candidate_component_id"]].append(sid)
    result=[]
    for sid in ids:
        q=source[sid];cid=q["near_candidate_component_id"]
        result.append(dict(sample_id=sid,latest_route=q["route"],
            near_candidate_component_id=cid,
            same_bundle_candidate_related_ids=sorted(set(groups[cid])-{sid}),
            near_candidate_review_required=q.get("near_candidate_review_required",False),
            source_notation_quality=copy.deepcopy(q.get("source_notation_quality",{})),
            overlap_quarantine=q["route"]=="quarantine_pending_overlap_review",
            gold_content_isolation=copy.deepcopy(q.get("gold_content_isolation",{"status":"not_assessed"})),
            development_exposure=copy.deepcopy(q.get("development_exposure",{"status":"not_assessed"})),
            external_benchmark_isolation=copy.deepcopy(q.get("external_benchmark_isolation",{"status":"not_assessed"})),
            training_eligible=False,evaluation_eligible=False,
            allowed_use="internal development only; no accuracy or training claim",
            automatic_source_correctness_acceptance=False))
    return result
