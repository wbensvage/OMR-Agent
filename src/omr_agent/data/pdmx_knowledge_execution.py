"""Retrospectively bind one existing F01 archive to the adopted knowledge contract.

This validates pinned receipts and archived text. It never runs a processor,
converter, renderer or model, and does not establish knowledge-guided behavior.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from omr_agent.data.pdmx_knowledge import get, assess_context, validate_implementation
from omr_agent.data.pdmx_research_access import pinned_json
from omr_agent.data.pdmx_rollback import prepare_restore
from omr_agent.data.pdmx_processing_scope import build_scope, validate_executed_operations
from omr_agent.data.pdmx_field_compare import FIELDS

FREEZE_SCHEMA = "B4-F01-new-optin-numeric-identity-v1"


def _one(rows, case_id):
    if not isinstance(rows, list):
        raise ValueError("A complete case ledger is required")
    matches = [row for row in rows if isinstance(row, dict) and row.get("id") == case_id]
    if len(matches) != 1:
        raise ValueError("Exact case identity is not unique")
    return matches[0]


def bind_archived_f01(run_directory, *, freeze_path, expected_freeze_sha256,
                     ledger_path, expected_ledger_sha256, case_id, root,
                     purpose="contract_inspection"):
    """Verify the freeze -> complete ledger -> result -> all-stage identity chain.

    Returned fields contain hashes/recorded outcomes, never raw ABC or references.
    Current code identity is checked; historical tool bindings remain recorded
    identities, not a new execution or a new assessment of source-image truth.
    """
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("Explicit nonempty case identity required")
    if purpose != "contract_inspection":
        raise ValueError("Archive binding grants contract_inspection only")
    spec = get("D.F01")
    context = assess_context(spec, purpose=purpose, evidence_roles={"candidate"})
    if not context["ready_for_caller_validation"]:
        raise ValueError("Knowledge context unavailable")
    implementation = validate_implementation(spec, root)
    freeze = pinned_json(freeze_path, expected_freeze_sha256)
    ledger = pinned_json(ledger_path, expected_ledger_sha256)
    if not isinstance(freeze, dict) or not isinstance(ledger, dict):
        raise ValueError("Freeze and ledger must be objects")
    if (freeze.get("schema") != FREEZE_SCHEMA or (type(freeze.get("source_data_calls")) is not int or freeze["source_data_calls"] != 0)
            or ledger.get("state") != "COMPLETE"
            or ledger.get("freeze_sha256") != expected_freeze_sha256):
        raise ValueError("Unsupported or incomplete frozen execution")
    planned = _one(freeze.get("cases"), case_id)
    terminal = _one(ledger.get("cases"), case_id)
    if (planned.get("rule") != "F01" or terminal.get("status") != "COMPLETE"
            or not isinstance(planned.get("abc"), str)
            or not isinstance(planned.get("expected"), str)):
        raise ValueError("The selected F01 case was not completed")
    historical = freeze.get("implementation", {}).get(spec.implementation.source_path, {})
    current_bytes = (Path(root) / spec.implementation.source_path).read_bytes()
    if historical.get("sha256") != sha256(current_bytes).hexdigest():
        raise ValueError("Historical processor source differs; do not relabel versions")
    directory = Path(run_directory)
    result_sha = terminal.get("result_sha256")
    receipt = pinned_json(directory / "result.json", result_sha)
    if not isinstance(receipt, dict):
        raise ValueError("Processor receipt must be an object")
    flags = receipt.get("flags")
    expected_flags = dict(enable_structural=False, enable_spelling=True,
                          enable_decoration_aliases=False, enable_letter_decorations=False)
    if flags != expected_flags or any(type(v) is not bool for v in flags.values()):
        raise ValueError("This binding supports the faithful F01-only optional pipeline")
    if receipt.get("base_profile") != spec.processor_profile:
        raise ValueError("The archived profile differs from the selected knowledge")
    scope = build_scope(receipt.get("source_group"), profile=spec.processor_profile,
                        task=receipt.get("task"), **flags)
    validate_executed_operations(scope, receipt)
    base_rules = [rule for rule, stage in spec.processor_pipeline if stage == "C1_to_C2"]
    logs = receipt.get("rules")
    if (not isinstance(logs, list) or any(not isinstance(row, dict) for row in logs)
            or [row.get("rule") for row in logs] != base_rules
            or any(row.get("status") not in ("unchanged", "held", "reader_checked_development", "rule_failed") for row in logs)):
        raise ValueError("Underlying pipeline logs are missing, duplicated or reordered")
    spelling = receipt.get("spelling", {})
    status = spelling.get("status")
    if status == "reader_checked_development":
        if receipt.get("c1_changed") is not True or not spelling.get("edits"):
            raise ValueError("A checked spelling change needs a recorded change")
        for reader in ("v238", "v245"):
            report = spelling.get("readers", {}).get(reader, {})
            comparison = report.get("fields", {})
            fields = comparison.get("fields", {})
            if (report.get("before_ok") is not True or report.get("after_ok") is not True
                    or set(fields) != set(FIELDS)
                    or comparison.get("all_compared_fields_equal") is not True
                    or any(not isinstance(fields[name], dict) or fields[name].get("equal") is not True
                           or type(fields[name].get("removed")) is not int or fields[name]["removed"] != 0
                           or type(fields[name].get("added")) is not int or fields[name]["added"] != 0
                           for name in FIELDS)):
                raise ValueError("The archived F01 field gate is incomplete or unequal")
    elif status == "unchanged":
        if receipt.get("c1_changed") is not False or spelling.get("edits"):
            raise ValueError("An unchanged spelling receipt contains edits")
    else:
        raise ValueError("F01 refusal/failure is preserved, not rebound as a success")
    original, archive = prepare_restore(directory, expected_result_sha256=result_sha, target="C0")
    stages = receipt["stage_artifacts"]["stages"]
    if (sha256(planned["abc"].encode("utf8")).hexdigest() != stages["C0"]["sha256"]
            or sha256(planned["expected"].encode("utf8")).hexdigest() != stages["C1"]["sha256"]
            or sha256(original).hexdigest() != stages["C0"]["sha256"]
            or terminal.get("c1_changed") is not receipt.get("c1_changed")
            or terminal.get("changed") is not receipt.get("c2_changed")):
        raise ValueError("Frozen expectation, ledger and archived stages disagree")
    normalized = planned["abc"].replace("\r\n", "\n").replace("\r", "\n")
    if (receipt.get("c1_changed") is not (sha256(normalized.encode("utf8")).hexdigest() != stages["C1"]["sha256"])
            or receipt.get("c2_changed") is not (stages["C1"]["sha256"] != stages["C2"]["sha256"])):
        raise ValueError("Stage-change flags contradict archived bytes")
    return dict(
        schema="paper-d-knowledge-archived-execution-v1",
        binding_kind="retrospective_existing_execution_not_knowledge_guided",
        knowledge_id=spec.knowledge_id, knowledge_version=spec.version,
        decision_version=spec.decision_version, registry_entry_ids=spec.registry_entry_ids,
        evidence_receipt=spec.evidence_receipt, implementation=implementation,
        task=dict(task_id=receipt["task"]["task_id"], version=receipt["task"]["version"],
                  role=receipt["task"]["role"], task_sha256=receipt["task_sha256"]),
        freeze_sha256=expected_freeze_sha256, ledger_sha256=expected_ledger_sha256,
        case_id=case_id, result_sha256=result_sha,
        stages={name: dict(stages[name]) for name in ("C0", "C1", "C2")},
        pipeline=[dict(rule=rule, stage=stage,
                       status=status if rule == "F01" else logs[base_rules.index(rule)]["status"])
                  for rule, stage in spec.processor_pipeline],
        stage_changes=dict(C0_to_C1=receipt["c1_changed"], C1_to_C2=receipt["c2_changed"]),
        archived_text_verified=archive["all_archived_stages_verified"],
        native_model_output=dict(status="NOT_PROVIDED",
            reason="C0 is the frozen ABC fixture, not evidence of a native model output"),
        component_validation=dict(recorded_C1_to_C2_reader_field_claim=receipt["task_claim"],
            independent_music_content="UNKNOWN", document_completeness="UNKNOWN",
            original_display="NA", native_to_ABC_conversion="NOT_PROVIDED"),
        new_music_execution=False, training_eligible=False, evaluation_eligible=False,
        E3_complete=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("--freeze", dest="freeze_path", type=Path, required=True)
    parser.add_argument("--expected-freeze-sha256", required=True)
    parser.add_argument("--ledger", dest="ledger_path", type=Path, required=True)
    parser.add_argument("--expected-ledger-sha256", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(bind_archived_f01(**vars(args)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
