"""Declared executable scope receipt; never a formal data eligibility gate."""
import argparse,json,hashlib
from pathlib import Path
from omr_agent.data.pdmx_processor import (
    PROFILE, TASK_CLAIM, PROCESS_FLAGS, implementation_manifest, select_rules,
    prepare_task_context, task_fingerprint, task_from_cli, equivalent,
)
from omr_agent.data.pdmx_field_compare import FIELDS
from omr_agent.rules.registry import REGISTRY
OPTIONAL={
 "F01":dict(flag="enable_spelling",layer="representation_spelling",gate="dual_reader_nine_fields",source="src/omr_agent/abc/spelling.py"),
 "F02":dict(flag="enable_decoration_aliases",layer="representation_project_alias",gate="dual_reader_nine_fields",source="src/omr_agent/abc/decorations.py"),
 "F03":dict(flag="enable_letter_decorations",layer="representation_protected_letters",gate="dual_reader_nine_fields_and_strict_svg",source="src/omr_agent/abc/letter_decorations.py")}
def build_scope(source_group,*,enable_structural=False,enable_spelling=False,enable_decoration_aliases=False,enable_letter_decorations=False,profile=PROFILE,task=None):
    task_context = prepare_task_context(
        source_group, task=task, profile=profile, enable_structural=enable_structural,
        enable_spelling=enable_spelling, enable_decoration_aliases=enable_decoration_aliases,
        enable_letter_decorations=enable_letter_decorations,
    )
    flags = task_context["flags"]
    active = task_context["processor_rules"]
    if any(r not in REGISTRY for r in active):raise ValueError("Unknown executable registry rule")
    entries=[dict(id=r,layer=REGISTRY[r].layer,kind=REGISTRY[r].kind,description=REGISTRY[r].description,gate="dual_reader_nine_fields",assumption="single_part_two_staff_piano" if r=="R51" else "toolchain_specific_not_musical_truth") for r in active]
    entries += [dict(id=r,**spec) for r,spec in OPTIONAL.items() if flags[spec["flag"]]]
    return dict(task=task_context,task_sha256=task_fingerprint(task_context),gate_fields=list(FIELDS),
      external_checks=task_context["external_checks"],schema="pdmx-declared-processing-scope-v1",processor_profile=profile,source_group=source_group,flags=flags,operations=entries,
      implementation=implementation_manifest(),source_independent_only=True,
      source_repairs_included=False,lossy_task_target_included=False,engraving_adapter_included=False,
      unsupported_or_not_certified=["Full legacy formatter migration","Arbitrary ABC dialect, macro, percussion or TAB support","Independent heldout generalization","Source image alignment and visual fidelity","Full notation and metadata preservation beyond stated checks"],
      limits=["Declared operations can be held; scope is not a successful execution receipt","Two reader versions share implementation blindspots","Runtime processor explicitly preserves secondary merged rests; standalone reader wrapper default remains unchanged","No operation here authorizes formal training or evaluation"],
      training_eligible=False,evaluation_eligible=False)
def validate_executed_operations(scope,result):
    for document in (scope, result):
        flags = document.get("flags")
        if not isinstance(flags, dict) or set(flags) != set(PROCESS_FLAGS):
            raise ValueError("Invalid processing switch receipt")
        profile = document.get("processor_profile", document.get("base_profile"))
        normalized = prepare_task_context(
            document.get("source_group"), profile=profile, task=document.get("task"), **flags
        )
        if document.get("task") != normalized or document.get("task_sha256") != task_fingerprint(normalized):
            raise ValueError("Task contract or canonical fingerprint differs")
        if document.get("gate_fields") != list(FIELDS):
            raise ValueError("Execution gate must cover all FIELDS, not the requested subset")
        if document.get("external_checks") != normalized["external_checks"]:
            raise ValueError("Processor cannot claim external semantic or visual execution")
    if scope["task"] != result["task"] or scope["task_sha256"] != result["task_sha256"]:
        raise ValueError("Scope and result have different task contracts")
    established = equivalent(result.get("baseline_readers"), result.get("final_readers"))
    expected_claim = dict(claim=TASK_CLAIM,
                          status="established" if established else "not_established", gate_stage="C1_to_C2")
    if result.get("task_claim") != expected_claim or result.get("reader_preserved") is not established:
        raise ValueError("Reader-field claim is not established by the complete raw9 snapshots")
    base_profile = scope["processor_profile"]
    flags = scope["flags"]
    expected = set(select_rules(base_profile, source_group=scope["source_group"],
                                enable_structural=flags["enable_structural"]))
    expected.update(rid for rid, spec in OPTIONAL.items() if flags[spec["flag"]])
    declared = [item["id"] for item in scope["operations"]]
    if len(declared) != len(set(declared)) or set(declared) != expected:
        raise ValueError("Declared operations differ from processor profile and switches")
    if result.get("base_profile") != base_profile:
        raise ValueError("Execution base profile differs from declared scope")
    expected_label = base_profile + "".join(
        "-" + rid + "-optin" for rid, spec in OPTIONAL.items() if flags[spec["flag"]]
    )
    if result.get("profile") != expected_label:
        raise ValueError("Execution profile label differs from declared scope")
    allowed = expected
    for log in result.get("rules",[]):
        if log["rule"] not in allowed:raise ValueError("Execution contains undeclared rule")
    for key,rid in (("spelling","F01"),("decoration_spelling","F02"),("letter_spelling","F03")):
        enabled = result.get(key,{}).get("enabled", False)
        if type(enabled) is not bool or enabled != flags[OPTIONAL[rid]["flag"]]:
            raise ValueError("Execution optional switch differs from declared scope")
        if enabled and rid not in allowed:raise ValueError("Execution contains undeclared optional operation")
    if result.get("source_group")!=scope["source_group"]:raise ValueError("Source group differs")
    if result.get("training_eligible") is not False or result.get("evaluation_eligible") is not False:raise ValueError("Development result claims formal eligibility")
    return True
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("--source-group",required=True);p.add_argument("--output",type=Path,required=True)
    for flag in ("structural","spelling","decoration-aliases","letter-decorations"):p.add_argument("--enable-"+flag,action="store_true")
    p.add_argument("--profile",default=PROFILE,help="Explicit development policy, not source fidelity certification")
    p.add_argument("--task-context",type=Path,help="JSON declarations only; no reference file is consumed")
    a=p.parse_args()
    task_context = task_from_cli(a)
    if a.output.exists():raise ValueError("Output exists")
    d=build_scope(a.source_group,profile=a.profile,task=task_context,enable_structural=a.enable_structural,enable_spelling=a.enable_spelling,enable_decoration_aliases=a.enable_decoration_aliases,enable_letter_decorations=a.enable_letter_decorations)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
