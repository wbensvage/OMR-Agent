"""Versioned development processor; source-independent gates do not certify gold."""
import argparse,json,hashlib
from pathlib import Path
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx import preservation_signature
from omr_agent.data.pdmx_field_compare import FIELDS
from omr_agent.agent.operators import apply_operator
from omr_agent.data.pdmx_rollback import stage_artifacts

COMPATIBILITY=("R21","S21","S22","S24")
PROFILE="pdmx-conservative-development-v5-rest-preserving"
FAITHFUL_PROFILE="pdmx-faithful-development-v1"
FAITHFUL_COMPATIBILITY=("S21","S22","S24")


def select_rules(profile=PROFILE, *, source_group, enable_structural=False):
    """Select declared development policy before any reader or spelling gate."""
    if profile == PROFILE:
        rules = COMPATIBILITY
    elif profile == FAITHFUL_PROFILE:
        rules = FAITHFUL_COMPATIBILITY
    else:
        raise ValueError(f"Unknown processor profile: {profile!r}")
    if enable_structural:
        if profile == FAITHFUL_PROFILE:
            raise ValueError("Faithful profile does not authorize structural R51 execution")
        if source_group != "source_piano_solo_2staff":
            raise ValueError("Structural subset requires explicit single-part two-staff piano source group")
        rules += ("R51",)
    return rules


TASK_ID = "abc-reader-field-preservation"
TASK_VERSION = "1"
TASK_ROLE = "development_processing"
TASK_CLAIM = "reader-field-preservation"
TASK_PROBLEM = "Check whether C1-to-C2 ABC rule processing preserves all nine raw fields under both reader versions."
PROCESS_FLAGS = ("enable_structural", "enable_spelling", "enable_decoration_aliases", "enable_letter_decorations")


def _declared_reference(value):
    """Metadata only: no path resolution, file reads, SHA or authority certification."""
    required = {"sha256", "claimed_role", "validation_owner"}
    if not isinstance(value, dict) or not required <= set(value) or set(value) - (required | {"path", "id"}):
        raise ValueError("Reference descriptor must contain only path/id, SHA, claimed role and validation owner")
    if not ({"path", "id"} & set(value)):
        raise ValueError("Reference descriptor requires a path or id")
    if any(not isinstance(item, str) or not item.strip() for item in value.values()):
        raise ValueError("Reference descriptor values must be nonempty strings")
    sha = value["sha256"].lower()
    if len(sha) != 64 or any(character not in "0123456789abcdef" for character in sha):
        raise ValueError("Invalid declared reference SHA")
    return dict(value, sha256=sha)


def prepare_task_context(source_group, *, task=None, profile=PROFILE, enable_structural=False,
                         enable_spelling=False, enable_decoration_aliases=False,
                         enable_letter_decorations=False):
    """One supported development task; focus fields never weaken the full raw9 gate."""
    flags = dict(enable_structural=enable_structural, enable_spelling=enable_spelling,
                 enable_decoration_aliases=enable_decoration_aliases,
                 enable_letter_decorations=enable_letter_decorations)
    if any(type(value) is not bool for value in flags.values()):
        raise TypeError("Processing switches must be boolean")
    if not isinstance(source_group, str) or not source_group.strip():
        raise ValueError("Explicit source group required")
    rules = select_rules(profile, source_group=source_group, enable_structural=enable_structural)
    base = dict(task_id=TASK_ID, version=TASK_VERSION, role=TASK_ROLE, problem=TASK_PROBLEM,
                requested_fields=list(FIELDS), image_tier="unknown", image=None,
                source_mode="not_used", source_group=source_group,
                reference_descriptors=[], claim=TASK_CLAIM)
    if task is None:
        task = base
    if not isinstance(task, dict):
        raise ValueError("Task context must be an object")
    derived = dict(
        binding_state="declared_unverified", gate_stage="C1_to_C2", gate_fields=list(FIELDS),
        preprocessing_note="F01/F02/F03 retain separate conditional opt-in gates; enabled alone does not establish proposal, execution or success",
        reader_versions=["v238", "v245"], processor_profile=profile,
        flags=flags, processor_rules=list(rules),
        external_checks={
            "source_bound_semantic13": {
                "status": "not_executed",
                "interface": "omr_agent.data.pdmx_semantic_state_audit.compare_semantic_state",
                "requires": ["source_xml", "reader_xml", "actual_converter_trace", "caller_verified_bindings"],
            },
            "original_pdf_visual": {"status": "not_executed"},
        },
        external_validation={name: "not_checked_by_processor"
                             for name in ("reference_descriptors", "rights", "use", "exposure")},
    )
    if set(task) - (set(base) | set(derived)) or (set(base) - {"image"}) - set(task):
        raise ValueError("Unknown or missing task context fields")
    for name in ("task_id", "version", "role", "problem", "claim", "source_group"):
        if task[name] != base[name]:
            raise ValueError("Unsupported task " + name)
    fields = task["requested_fields"]
    if (not isinstance(fields, list) or not fields
            or any(not isinstance(field, str) or field not in FIELDS for field in fields)
            or len(fields) != len(set(fields))):
        raise ValueError("Requested fields must be nonempty, unique members of FIELDS")
    if task["image_tier"] not in ("original_pdf", "synthetic", "symbol_only", "unknown"):
        raise ValueError("Unsupported image tier")
    if task["source_mode"] not in ("not_used", "external_reference"):
        raise ValueError("Unsupported source mode")
    refs = task["reference_descriptors"]
    if not isinstance(refs, list):
        raise ValueError("Reference descriptors must be a list")
    image = task.get("image")
    if task["image_tier"] == "symbol_only" and image is not None:
        raise ValueError("symbol_only tasks require image=null")
    normalized = dict(base, requested_fields=[field for field in FIELDS if field in fields],
                      image_tier=task["image_tier"],
                      image=None if image is None else _declared_reference(image),
                      source_mode=task["source_mode"],
                      reference_descriptors=[_declared_reference(ref) for ref in refs], **derived)
    for name, expected in derived.items():
        if name in task and task[name] != expected:
            raise ValueError("Unsupported task declaration: " + name)
    return normalized


def task_fingerprint(task):
    return hashlib.sha256(json.dumps(task, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode("utf8")).hexdigest()


def _task_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate task metadata key")
        result[key] = value
    return result


def task_from_cli(args):
    flags = {name: getattr(args, name) for name in PROCESS_FLAGS}
    default = prepare_task_context(args.source_group, profile=args.profile, **flags)
    if args.task_context is None:
        return default
    if args.task_context.suffix.lower() != ".json":
        raise ValueError("Task context must be a JSON metadata file")
    task = json.loads(args.task_context.read_text(encoding="utf-8-sig"),
                      object_pairs_hook=_task_json_pairs)
    return prepare_task_context(args.source_group, profile=args.profile, task=task, **flags)


def _complete_reader_snapshot(snapshot):
    if (not isinstance(snapshot, dict) or snapshot.get("ok") is not True
            or snapshot.get("signature") is None):
        return False
    fields = snapshot.get("field_signatures")
    if not isinstance(fields, dict) or set(fields) != set(FIELDS):
        return False
    for value in fields.values():
        if not isinstance(value, dict) or type(value.get("count")) is not int or value["count"] < 0:
            return False
        sha = value.get("sha256")
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            return False
    return True


def digest(text):return hashlib.sha256(text.encode("utf-8")).hexdigest()
def inspect(text):
    readers={}
    for version in ("v238","v245"):
        try:
            r=abc2xml(text,version,preserve_merged_rests=True)
            readers[version]=dict(ok=r.ok,messages=r.messages,preserve_merged_rests=True)
            if r.ok:
                readers[version]["signature"]=preservation_signature(r.output)
                from omr_agent.data.pdmx_field_compare import collect
                fields=collect(r.output)
                readers[version]["field_signatures"]={
                    key:dict(count=sum(value.values()),sha256=digest(json.dumps(value,sort_keys=True,separators=(",",":"))))
                    for key,value in fields.items()}

        except Exception as e:readers[version]=dict(ok=False,error=repr(e))
    return readers
def equivalent(a,b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    return all(_complete_reader_snapshot(a.get(version)) and _complete_reader_snapshot(b.get(version))
               and a[version]["signature"] == b[version]["signature"]
               and a[version]["field_signatures"] == b[version]["field_signatures"]
               for version in ("v238", "v245"))

def checked_spelling_proposal(text,proposer,rule):
    from omr_agent.data.pdmx_field_compare import compare
    candidate,edits=proposer(text)
    report=dict(rule=rule,edits=edits,
                before_sha256=digest(text),proposal_sha256=digest(candidate),status="unchanged")
    if candidate==text:return text,report,None
    readers={};keep=True
    for version in ("v238","v245"):
        a,b=abc2xml(text,version,preserve_merged_rests=True),abc2xml(candidate,version,preserve_merged_rests=True)
        result=dict(before_ok=a.ok,after_ok=b.ok,before_messages=a.messages,after_messages=b.messages,preserve_merged_rests=True)
        if a.ok and b.ok:
            result["fields"]=compare(a.output,b.output)
            keep=keep and result["fields"]["all_compared_fields_equal"]
        else:keep=False
        readers[version]=result
    report.update(readers=readers,status="reader_checked_development" if keep else "held")
    return candidate if keep else text,report,candidate

def spelling_proposal(text):
    from omr_agent.abc.spelling import explicit_half_lengths
    return checked_spelling_proposal(text,explicit_half_lengths,"F01_explicit_integer_half_length")

def decoration_spelling_proposal(text):
    from omr_agent.abc.decorations import propose_decoration_aliases
    return checked_spelling_proposal(text,propose_decoration_aliases,"F02_project_decoration_aliases")

def letter_spelling_proposal(text,render_validation_root=None):
    from omr_agent.abc.letter_decorations import propose_letter_decorations
    candidate,report,raw=checked_spelling_proposal(text,propose_letter_decorations,"F03_protected_letter_decorations")
    report["policy"]={"segno":"preserved","U_redefined_symbols":"preserved"}
    if report["status"]!="reader_checked_development":return candidate,report,raw
    if render_validation_root is None:
        report["status"]="held_renderer_validation_required";return text,report,raw
    from omr_agent.data.pdmx_render_gate import validate_drawing
    import uuid
    try:
        drawing=validate_drawing(text,candidate,Path(render_validation_root)/("F03_"+uuid.uuid4().hex))
        report["drawing_validation"]=drawing
        report["status"]="reader_and_drawing_checked_development" if drawing["ok"] else "held_renderer_or_drawing_difference"
        return candidate if drawing["ok"] else text,report,raw
    except Exception as e:
        report.update(status="held_renderer_failure",renderer_error=repr(e));return text,report,raw

def process(text,source_group,enable_structural=False,*,enable_spelling=False,enable_decoration_aliases=False,enable_letter_decorations=False,render_validation_root=None,profile=PROFILE,task=None):
    task_context = prepare_task_context(source_group, task=task, profile=profile,
        enable_structural=enable_structural, enable_spelling=enable_spelling,
        enable_decoration_aliases=enable_decoration_aliases, enable_letter_decorations=enable_letter_decorations)
    rules = tuple(task_context["processor_rules"])
    c1=text.replace("\r\n","\n").replace("\r","\n")
    spelling=dict(enabled=bool(enable_spelling),status="disabled",rule="F01_explicit_integer_half_length")
    spelling_candidate=None
    if enable_spelling:
        c1,spelling,spelling_candidate=spelling_proposal(c1)
        spelling["enabled"]=True
    decoration_spelling=dict(enabled=bool(enable_decoration_aliases),status="disabled",rule="F02_project_decoration_aliases")
    decoration_candidate=None
    if enable_decoration_aliases:
        c1,decoration_spelling,decoration_candidate=decoration_spelling_proposal(c1)
        decoration_spelling["enabled"]=True
    letter_spelling=dict(enabled=bool(enable_letter_decorations),status="disabled",rule="F03_protected_letter_decorations")
    letter_candidate=None
    if enable_letter_decorations:
        c1,letter_spelling,letter_candidate=letter_spelling_proposal(c1,render_validation_root)
        letter_spelling["enabled"]=True
    current=c1;checks=inspect(current);baseline=checks
    proposals=[];logs=[]
    if spelling_candidate is not None:proposals.append(dict(rule="F01",text=spelling_candidate))
    if decoration_candidate is not None:proposals.append(dict(rule="F02",text=decoration_candidate))
    if letter_candidate is not None:proposals.append(dict(rule="F03",text=letter_candidate))
    for rule in rules:
        try:
            candidate,trace=apply_operator(current,rule)
            if candidate==current:
                logs.append(dict(rule=rule,status="unchanged"));continue
            checked=inspect(candidate);keep=equivalent(checks,checked)
            proposals.append(dict(rule=rule,text=candidate))
            logs.append(dict(rule=rule,status="reader_checked_development" if keep else "held",
                             before_sha256=digest(current),proposal_sha256=digest(candidate),
                             trace=trace,checks_after=checked,
                             changed_reader_fields={v:[k for k,value in checks[v].get("field_signatures",{}).items()
                                if value!=checked[v].get("field_signatures",{}).get(k)] for v in ("v238","v245")}))
            if keep:current,checks=candidate,checked
        except Exception as e:logs.append(dict(rule=rule,status="rule_failed",error=repr(e)))
    # Rejected changes remain rejected on a second run; report raw fixed point separately.
    raw=current
    try:
        for rule in rules:raw,_=apply_operator(raw,rule)
        fixed=(raw==current)
    except Exception:fixed=False
    preserved = equivalent(baseline, checks)
    return dict(task=task_context,task_sha256=task_fingerprint(task_context),flags=dict(task_context["flags"]),gate_fields=list(FIELDS),
                task_claim=dict(claim=TASK_CLAIM,status="established" if preserved else "not_established",gate_stage="C1_to_C2"),
                external_checks=task_context["external_checks"],reader_profile=dict(versions=["v238","v245"],preserve_merged_rests=True),base_profile=profile,profile=profile+("-F01-optin" if enable_spelling else "")+("-F02-optin" if enable_decoration_aliases else "")+("-F03-optin" if enable_letter_decorations else ""),source_group=source_group,C0=text,C1=c1,C2=current,
                spelling=spelling,decoration_spelling=decoration_spelling,letter_spelling=letter_spelling,c1_changed=c1!=text.replace("\r\n","\n").replace("\r","\n"),
                proposals=proposals,rules=logs,baseline_readers=baseline,final_readers=checks,
                stage_artifacts=stage_artifacts(dict(C0=text,C1=c1,C2=current)),
                reader_preserved=preserved,raw_rules_fixed_point=fixed,
                c2_changed=current!=c1,training_eligible=False,evaluation_eligible=False,
                limits=["C1 optional F01/F02/F03 experimental spellings, not full normalization",
                        "Reader preservation is not independent source/engraving acceptance",
                        "R21 can be held due accidental parentheses changes",
                        "No automatic lyric omission or placeholder substitution",
                        "No formal dataset split or source alignment assigned"])
def implementation_manifest():
    from omr_agent.abc.tools import paths
    root=Path(__file__).resolve().parents[3]
    relative=[
        "src/omr_agent/data/pdmx_processor.py",
        "src/omr_agent/data/pdmx_rollback.py",
        "src/omr_agent/data/pdmx_processing_scope.py",
        "src/omr_agent/rules/repairs/filler.py",
        "src/omr_agent/data/pdmx.py",
        "src/omr_agent/data/pdmx_field_compare.py",
        "src/omr_agent/abc/spelling.py",
        "src/omr_agent/abc/decorations.py",
        "src/omr_agent/abc/letter_decorations.py",
        "src/omr_agent/abc/svg_compare.py",
        "src/omr_agent/data/pdmx_render_gate.py",
        "src/omr_agent/abc/part_labels.py",
        "src/omr_agent/abc/tools.py",
        "src/omr_agent/rules/registry.py",
        "src/omr_agent/agent/operators.py",
    ]
    files={name:root/name for name in relative}
    for version,path in paths()["abc2xml"].items():
        files["abc2xml_"+version]=Path(path)
    return {name:dict(path=str(path.resolve()),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for name,path in sorted(files.items())}

def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument("input",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--source-group",required=True);p.add_argument("--enable-structural",action="store_true")
    p.add_argument("--profile",default=PROFILE,help="Explicit development policy; not a visual correctness certificate")
    p.add_argument("--enable-spelling",action="store_true",help="Opt-in F01 integer half-length spelling; dual-reader field checks; development only")
    p.add_argument("--enable-decoration-aliases",action="store_true",help="Opt-in project decoration spelling aliases; preserve breath/fingering; development only")
    p.add_argument("--enable-letter-decorations",action="store_true",help="Opt-in F03 protected letter decorations, requires strict renderer gate")
    p.add_argument("--task-context",type=Path,help="JSON task declarations only; references are never loaded")
    a=p.parse_args()
    task_context = task_from_cli(a)
    if a.output.exists():raise ValueError("Output already exists; use a new version directory")
    text=a.input.read_bytes().decode("utf-8-sig")
    a.output.mkdir(parents=True)
    result=process(text,a.source_group,a.enable_structural,profile=a.profile,task=task_context,enable_spelling=a.enable_spelling,enable_decoration_aliases=a.enable_decoration_aliases,enable_letter_decorations=a.enable_letter_decorations,render_validation_root=a.output/"validation" if a.enable_letter_decorations else None)
    for c in ("C0","C1","C2"):(a.output/(c+".abc")).write_bytes(result.pop(c).encode("utf-8"))
    proposals=result.pop("proposals")
    for i,proposal in enumerate(proposals):(a.output/(str(i)+"_"+proposal["rule"]+"_proposal.abc")).write_bytes(proposal["text"].encode("utf-8"))
    result["implementation_manifest"]=implementation_manifest()
    result["result_schema"]="pdmx-development-result-v1"
    result["input_sha256"]=hashlib.sha256(a.input.read_bytes()).hexdigest()
    result["implementation_sha256"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (a.output/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
