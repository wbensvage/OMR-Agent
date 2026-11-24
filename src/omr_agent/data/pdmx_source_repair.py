"""Replay explicit source-bound repairs; never generalize a case plan automatically."""
import hashlib
from pathlib import Path
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx import sha256
from omr_agent.data.pdmx_field_compare import compare
ALLOWED={
 "source_notation_repair":{"ties_and_notation","clefs","directions","part_metadata","key_meter_attributes"},
 "engraving_redistribution":{"per_note_voices","rests","ties_and_notation","clefs"},
 "metadata_repair":{"directions","part_metadata"},
}
def text_sha(text):return hashlib.sha256(text.encode("utf-8")).hexdigest()
def apply_plan(text,plan,root):
    if text_sha(text)!=plan.get("input_text_sha256"):
        raise ValueError("Input snapshot mismatch")
    kind=plan.get("kind")
    if kind not in ALLOWED:raise ValueError("Unknown repair kind")
    permitted=set(plan.get("allowed_changed_fields",[]))
    if not permitted.issubset(ALLOWED[kind]):raise ValueError("Disallowed field policy")
    root=Path(root).resolve()
    evidence=plan.get("source_evidence",[])
    if not evidence:raise ValueError("Source evidence required")
    for item in evidence:
        relative=item.get("path")
        if not isinstance(relative,str) or not relative:raise ValueError("Missing evidence path")
        target=(root/relative).resolve()
        if not target.is_relative_to(root) or not target.is_file():raise ValueError("Unsafe or missing evidence")
        if sha256(target)!=item.get("sha256"):raise ValueError("Source evidence changed")
    current=text;log=[]
    for edit in plan.get("edits",[]):
        before=edit.get("before");after=edit.get("after")
        if not isinstance(before,str) or not before or not isinstance(after,str):raise ValueError("Invalid literal edit")
        if current.count(before)!=1:raise ValueError("Ambiguous or missing edit context")
        current=current.replace(before,after,1)
        log.append({"before":before,"after":after})
    checks={}
    for version in ("v238","v245"):
        a,b=abc2xml(text,version),abc2xml(current,version)
        if not a.ok or not b.ok:raise ValueError("Reader failure")
        comparison=compare(a.output,b.output)
        changed={k for k,v in comparison["fields"].items() if not v["equal"]}
        if changed-permitted:raise ValueError("Unexpected field changes: "+",".join(sorted(changed-permitted)))
        checks[version]=comparison
    return current,{"kind":kind,"input_sha256":text_sha(text),"output_sha256":text_sha(current),
       "edits":log,"source_evidence":evidence,"checks":checks,
       "human_acceptance":"pending","training_eligible":False,"evaluation_eligible":False,
       "limits":["An explicit case repair is not an automatic general rule",
                 "Allowed field changes are not a proof of independent source correctness",
                 "No arbitrary code, fuzzy replacement or unknown input snapshot permitted"]}
