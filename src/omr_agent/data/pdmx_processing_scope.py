"""Declared executable scope receipt; never a formal data eligibility gate."""
import argparse,json,hashlib
from pathlib import Path
from omr_agent.data.pdmx_processor import PROFILE,implementation_manifest,select_rules
from omr_agent.rules.registry import REGISTRY
OPTIONAL={
 "F01":dict(flag="enable_spelling",layer="representation_spelling",gate="dual_reader_nine_fields",source="src/omr_agent/abc/spelling.py"),
 "F02":dict(flag="enable_decoration_aliases",layer="representation_project_alias",gate="dual_reader_nine_fields",source="src/omr_agent/abc/decorations.py"),
 "F03":dict(flag="enable_letter_decorations",layer="representation_protected_letters",gate="dual_reader_nine_fields_and_strict_svg",source="src/omr_agent/abc/letter_decorations.py")}
def build_scope(source_group,*,enable_structural=False,enable_spelling=False,enable_decoration_aliases=False,enable_letter_decorations=False,profile=PROFILE):
    flags=dict(enable_structural=enable_structural,enable_spelling=enable_spelling,enable_decoration_aliases=enable_decoration_aliases,enable_letter_decorations=enable_letter_decorations)
    if any(type(v) is not bool for v in flags.values()):raise TypeError("Scope switches must be boolean")
    if not isinstance(source_group,str) or not source_group.strip():raise ValueError("Explicit source group required")
    active = select_rules(profile, source_group=source_group, enable_structural=enable_structural)
    if any(r not in REGISTRY for r in active):raise ValueError("Unknown executable registry rule")
    entries=[dict(id=r,layer=REGISTRY[r].layer,kind=REGISTRY[r].kind,description=REGISTRY[r].description,gate="dual_reader_nine_fields",assumption="single_part_two_staff_piano" if r=="R51" else "toolchain_specific_not_musical_truth") for r in active]
    entries += [dict(id=r,**spec) for r,spec in OPTIONAL.items() if flags[spec["flag"]]]
    return dict(schema="pdmx-declared-processing-scope-v1",processor_profile=profile,source_group=source_group,flags=flags,operations=entries,
      implementation=implementation_manifest(),source_independent_only=True,
      source_repairs_included=False,lossy_task_target_included=False,engraving_adapter_included=False,
      unsupported_or_not_certified=["Full legacy formatter migration","Arbitrary ABC dialect, macro, percussion or TAB support","Independent heldout generalization","Source image alignment and visual fidelity","Full notation and metadata preservation beyond stated checks"],
      limits=["Declared operations can be held; scope is not a successful execution receipt","Two reader versions share implementation blindspots","Runtime processor explicitly preserves secondary merged rests; standalone reader wrapper default remains unchanged","No operation here authorizes formal training or evaluation"],
      training_eligible=False,evaluation_eligible=False)
def validate_executed_operations(scope,result):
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
    a=p.parse_args()
    if a.output.exists():raise ValueError("Output exists")
    d=build_scope(a.source_group,profile=a.profile,enable_structural=a.enable_structural,enable_spelling=a.enable_spelling,enable_decoration_aliases=a.enable_decoration_aliases,enable_letter_decorations=a.enable_letter_decorations)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
