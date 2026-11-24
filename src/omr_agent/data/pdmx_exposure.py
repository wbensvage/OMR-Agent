"""Conservative development exposure linkage; matching IDs are candidates only."""
from pathlib import PurePosixPath
import re
def metadata_numeric_key(value):
    if not isinstance(value,str):return None
    value=value.replace("\\\\","/")
    p=PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts or ":" in value:return None
    if not p.parts or p.parts[0]!="metadata" or p.suffix!=".json":return None
    return p.stem if re.fullmatch(r"[0-9]+",p.stem) else None
def external_filename_key(value):
    return value if isinstance(value,str) and re.fullmatch(r"[0-9]+",value) else None

def propagate_development_exposure(rows,observed_ids,reason):
    import copy
    rows=list(rows);observed_ids=set(observed_ids)
    ids=[r["sample_id"] for r in rows]
    if len(ids)!=len(set(ids)):raise ValueError("Duplicate source IDs")
    if not observed_ids<=set(ids):raise ValueError("Unknown observed source ID")
    if not isinstance(reason,str) or not reason.strip():raise ValueError("Missing exposure reason")
    touched={r["near_candidate_component_id"] for r in rows if r["sample_id"] in observed_ids}
    result=copy.deepcopy(rows)
    for r in result:
        if r["near_candidate_component_id"] not in touched:continue
        r["route"]="quarantine_pending_overlap_review"
        d=r.setdefault("development_exposure",{})
        d["status"]="observed_or_candidate_associated"
        d["reasons"]=sorted(set(d.get("reasons",[]))|{reason})
        if r["sample_id"] in observed_ids:d["direct_reasons"]=sorted(set(d.get("direct_reasons",[]))|{reason})
        r["training_eligible"]=False;r["evaluation_eligible"]=False
    return result
