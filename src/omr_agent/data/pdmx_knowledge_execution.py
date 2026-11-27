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

SOURCE_FIELDS = (
    "pitched_event_Fraction_voice_staff_chordordinal",
    "numeric_fingering_sequence_note_anchor",
    "visible_hidden_rest_interval_union",
    "tie_slur_endpoint_graph",
)


def source_topic_associations():
    """Legacy topics are not evidence of execution of the current callable."""
    return [dict(knowledge_id=kid, knowledge_version=get(kid).version,
                 legacy_field=field, current_checker_execution="UNSUPPORTED_NOT_EXECUTED",
                 not_equivalent_to_current_api=True)
            for kid, field in (("D.STAFF01", SOURCE_FIELDS[0]),
                               ("D.RHYTHM01", SOURCE_FIELDS[2]),
                               ("D.TIES01", SOURCE_FIELDS[3]))]


def bind_archived_semantic_diagnostic(review_path, *, expected_review_sha256, root,
                                      purpose="contract_inspection"):
    """Consume reviewed historical semantic results, never reference music bytes.

    The independent, SHA-pinned review attests valid-path compatibility. The old
    execution SHA and current static implementation SHA remain separate facts.
    """
    if purpose != "contract_inspection":
        raise ValueError("Semantic cache permits contract_inspection only")
    root = Path(root).resolve()

    def path_for(value):
        path = Path(value)
        path = (root/path).resolve() if not path.is_absolute() else path.resolve()
        if not path.is_relative_to(root):
            raise ValueError("Metadata/code path outside repository")
        return path

    path = path_for(review_path)
    if path.suffix.lower() != ".json":
        raise ValueError("Review must be pinned JSON")
    review = pinned_json(path, expected_review_sha256)
    if (review.get("schema") != "paper-d-independent-code-review-increment-v1"
            or review.get("reviewer") != "B"
            or review.get("verdict") !=
            "PASS_FOR_HISTORICAL_CACHE_INHERITANCE_AND_STATIC_VALID_MAP_COMPATIBILITY"):
        raise ValueError("Independent compatibility review required")
    pins = review["pins"]
    for name, digest in pins.items():
        pinned = path_for(name)
        if pinned.suffix.lower() not in (".json", ".py", ".before"):
            raise ValueError("Only reviewed JSON/code may be read")
        if sha256(pinned.read_bytes()).hexdigest() != digest:
            raise ValueError("Reviewed metadata/code drift")

    base = "data/PDMX/source_rebuilt372_semantic_state_20261121_01/"
    old = "data/PDMX/source_rebuilt372_independent_fields_20261121_04/rows/5812012.json"
    policy_name = ("data/PDMX/actual_binding_firstsource_bridge_20261122_01/"
                   "FROZEN_BINDINGS_FIELD_SCHEMA_AND_EXECUTION_POLICY.json")

    def load(name):
        return pinned_json(path_for(name), pins[name])

    protocol, inputs = load(base+"FROZEN_SEMANTIC_PROTOCOL.json"), load(base+"FROZEN_SEMANTIC_INPUTS372.json")
    row, provenance = load(base+"rows/5812012.json"), load(old)
    summary, terminal, policy = load(base+"summary.json"), load(base+"status.json"), load(policy_name)
    historical_module = ".local/paper_d_provenance_maps_20261124/v1/pdmx_semantic_state_audit.py.before"
    caller = "scripts/pdmx_source_rebuilt372_semantic_state_20261121.py"
    if (protocol["module_sha256"] != pins[historical_module]
            or protocol["runner_sha256"] != pins[caller]
            or protocol["inputs_sha256"] != pins[base+"FROZEN_SEMANTIC_INPUTS372.json"]
            or summary["module_sha256"] != protocol["module_sha256"]
            or summary["protocol_sha256"] != pins[base+"FROZEN_SEMANTIC_PROTOCOL.json"]
            or summary["state"] != "complete" or summary["denominator"] != 372
            or terminal["state"] != "complete"
            or terminal["summary_sha256"] != pins[base+"summary.json"]):
        raise ValueError("Historical execution chain differs")
    selected = [r for r in inputs if r.get("filename") == "5812012"]
    if len(inputs) != 372 or len(selected) != 1:
        raise ValueError("Historical frame/case identity differs")
    selected = selected[0]
    if (row["filename"] != "5812012" or policy["case_ID"] != "5812012"
            or len({r["source_ID"] for r in (row, selected, policy, provenance)}) != 1
            or row["old04_sha256"] != pins[old]
            or selected["actual_provenance_report"]["sha256"] != pins[old]
            or set(row["versions"]) != {"v238", "v245"}):
        raise ValueError("Source/provenance identity differs")
    from omr_agent.data.pdmx_semantic_state_audit import STATE_FIELDS, validated_reader_maps
    field_names = set(STATE_FIELDS) | {"other_attribute_coverage", "logical_staff_topology",
        "direction_semantic_events", "direction_spanner_connectivity", "rest_intervals"}
    views = []
    for version in ("v238", "v245"):
        chosen = [r for r in policy["selected"] if r["reader"] == version]
        if len(chosen) != 1:
            raise ValueError("Reader selection differs")
        chosen = chosen[0]
        source, candidate = chosen["source_reference"], chosen["candidate_reader_XML"]
        if (chosen["old_semantic_report"]["sha256"] != pins[base+"rows/5812012.json"]
                or source["sha256"] != selected["source_member"]["sha256"]
                or candidate["sha256"] != selected["reader_XML"][version]["sha256"]):
            raise ValueError("Source/candidate cached binding differs")
        validated_reader_maps(provenance["versions"][version]["provenance"])
        report = row["versions"][version]
        if set(report["fields"]) != field_names:
            raise ValueError("All thirteen historical fields required")
        fields = {name: {key: value for key, value in value.items()
                        if key in ("status", "equal", "complete", "equal_over_complete", "removed", "added")}
                  for name, value in report["fields"].items()}
        if any(r.get("status") not in ("EQUAL", "DIFF", "NA") for r in fields.values()):
            raise ValueError("Unrecognized historical field status")
        associations = []
        for kid in ("D.STAFF01", "D.STATE01", "D.RHYTHM01", "D.DIRECTIONS01"):
            spec = get(kid)
            implementation = validate_implementation(spec, root)
            associations.append(dict(knowledge_id=kid, knowledge_version=spec.version,
                decision_version=spec.decision_version, role="checker",
                evidence_roles=list(spec.required_evidence_roles), current_implementation=implementation,
                fields={name:fields[name] for name in spec.supported_fields}))
        views.append(dict(reader=version, source=source, candidate=candidate,
            fields=fields, knowledge_bindings=associations,
            all_declared_components_complete_equal=report["all_declared_components_complete_equal"]))
    return dict(schema="paper-d-historical-semantic-cache-binding-v1", case_id="5812012",
        evidence_role="source_reference", purpose=purpose, views=views,
        review_sha256=expected_review_sha256, historical_result_sha256=pins[base+"rows/5812012.json"],
        historical_module_sha256=protocol["module_sha256"], historical_caller_sha256=pins[caller],
        current_checker_execution="NOT_NEWLY_EXECUTED",
        compatibility="INDEPENDENTLY_REVIEWED_STATIC_VALID_MAP_PATH_ONLY",
        payload_identity="HISTORICAL_HASH_ATTESTATION_NOT_REHASHED_NOW",
        historical_semantic_frame=dict(cases=372, reader_views=744, state="complete"),
        current_association=dict(selected_views=2, other_views_not_selected=742),
        raw_reference_examples_exported=False, new_music_payload_reads=0, new_checker_calls=0,
        training_eligible=False, evaluation_eligible=False, whole_document="HELD",
        independent_quality="UNKNOWN", score_delta=0)


def bind_archived_source_diagnostic(receipt_path, *, expected_receipt_sha256, root,
                                    purpose="contract_inspection"):
    """Associate two historical source diagnostics using metadata/results only.

    XML, ABC, MXL and raw record bodies are never opened. Old descriptor hashes
    remain declarations verified by the historical outer bridge, not a new
    identity or musical-content inspection of those payloads.
    """
    if purpose != "contract_inspection":
        raise ValueError("Source archive permits contract_inspection only")
    root = Path(root).resolve()
    def load(binding):
        path = Path(binding["path"])
        if not path.is_absolute():
            path = root/path
        if path.suffix.lower() != ".json" or not path.resolve().is_relative_to(root):
            raise ValueError("Only in-repository pinned JSON metadata may be opened")
        return pinned_json(path, binding["sha256"])
    receipt = load(dict(path=str(receipt_path), sha256=expected_receipt_sha256))
    if (receipt.get("wholeHELD_and_usefalse") is not True
            or receipt.get("controller_status", {}).get("state") != "COMPLETE_ACTUAL_TWO_VIEW_DIAGNOSTIC"):
        raise ValueError("Incomplete or upgraded historical source scope")
    policy = load(receipt["policy"])
    aggregate = load(receipt["results"])
    summary = load(receipt["summary"])
    frame = load(receipt["full744_denominator"])
    if (policy.get("case_ID") != "5812012" or aggregate.get("case_ID") != "5812012"
            or summary.get("case_ID") != "5812012"
            or aggregate.get("planned_views") != 2 or aggregate.get("terminal_views") != 2
            or frame.get("frame_views") != 744 or frame.get("selected_views") != 2
            or frame.get("other742_status") != "NOT_AUTHORIZED_NOT_EXECUTED"
            or frame.get("not_budget_failure_or_musicalNA") is not True
            or frame.get("no_sample_replacement") is not True
            or tuple(policy["field_contract"]["mapped"]) != SOURCE_FIELDS):
        raise ValueError("Historical identity, field scope or denominator differs")
    assets = {Path(row["path"]).name: row for row in policy["bindings"]}
    trace_binding = assets["ACTUAL_CONVERTER_VOICE_STAFF_TRACE.json"]
    trace = load(trace_binding)
    producer = policy["reader_producer"]
    if producer["reader_versions"] != ["v238", "v245"] or producer["preserve_merged_rests"] is not True:
        raise ValueError("Reader profile differs")
    for key, name in (("result","result.json"),("cachedABC","source_rebuilt.abc")):
        if any(producer[key].get(field) != assets[name].get(field) for field in ("path","sha256")):
            raise ValueError("Historical producer and cached ABC bindings differ")
    artifacts = {str(Path(row["path"]).resolve()): row for row in receipt["artifacts"]}
    views = []
    for version in ("v238", "v245"):
        base = Path(receipt_path).parent/"execution"/version
        final_binding = artifacts[str((base/"FINAL_VIEW_RESULT.json").resolve())]
        mapping_binding = artifacts[str((base/"ACTUAL_MAPPING_AND_BINDING_VERIFICATION.json").resolve())]
        result, verification = load(final_binding), load(mapping_binding)
        if (result["case_ID"] != "5812012" or result["reader"] != version
                or result["terminal"] != "ACTUAL_DECLARED_FIELD_DIAGNOSTIC_COMPLETE"
                or result["whole_document_status"] != "HELD" or result["use_eligible"] is not False
                or set(result["mapped_fields"]) != set(SOURCE_FIELDS)):
            raise ValueError("View identity or HELD boundary differs")
        old_rows = [row for row in aggregate["rows"] if row.get("reader") == version]
        if len(old_rows) != 1 or old_rows[0] != result:
            raise ValueError("Aggregate and per-view receipts differ")
        request = verification["request"]
        source = request["source_metadata"]["asset_binding"]
        candidate = request["candidate_metadata"]["asset_binding"]
        if (request["case_ID"] != "5812012" or request["source_ID"] != policy["source_ID"]
                or source != assets["source_member.xml"]
                or candidate != assets["rebuilt_"+version+".xml"]
                or verification["outer_verification"]["actual_converter_trace"] != trace):
            raise ValueError("Source/candidate/actual-trace identity chain differs")
        from omr_agent.data.pdmx_semantic_state_audit import validated_reader_maps
        validated_reader_maps(request["actual_provenance"])
        fields = {name: {key: value for key, value in report.items()
                         if key in ("status", "equal", "complete", "removed", "added",
                                    "reference_records", "raw_candidate_records", "projected_candidate_records",
                                    "flags", "source_issues", "candidate_issues")}
                  for name, report in result["mapped_fields"].items()}
        views.append(dict(reader=version, result_sha256=final_binding["sha256"],
            binding_verification_sha256=mapping_binding["sha256"],
            raw9={name:report["status"] for name,report in result["raw_literal_V2"].items()},
            legacy_mapped_fields=fields, source=source, candidate=candidate,
            source_issues=result["source_issues"],candidate_issues=result["candidate_issues"],
            identity_coverage_flags=result["identity_coverage_flags"],
            current_mapping_shape="VALIDATED_METADATA_ONLY_NOT_XML_EXECUTION",
            whole_document="HELD", use_eligible=False))
    for association in source_topic_associations():
        validate_implementation(get(association["knowledge_id"]),root)
    return dict(schema="paper-d-knowledge-historical-source-association-v1",
        association_kind="historical_source_bound_evidence", case_id="5812012",
        current_checker_execution="UNSUPPORTED_NOT_EXECUTED",
        incompatibility="Legacy coordinate-field-record-v1 four-field reports are not current semantic-state-v1 or current notation-graph callable results",
        topics=source_topic_associations(), views=views,
        unassociated_legacy_fields=[SOURCE_FIELDS[1]],
        denominator=dict(frame_views=744,executed=2,not_authorized_not_executed=742),
        cached_ABC_descriptor=producer["cachedABC"], reader_producer=producer,
        actual_converter_trace=trace_binding,
        payload_identity_status="HISTORICAL_OUTER_BRIDGE_ATTESTATION_NOT_REHASHED_NOW",
        source_PDF_truth="NA", music_content="NOT_NEWLY_EVALUATED", completeness="UNKNOWN",
        raw_XML_ABC_MXL_payload_reads=0,new_XML_parser_or_music_calls=0,
        raw_reference_examples_exported=False, training_eligible=False,evaluation_eligible=False,
        whole_document="HELD",use_eligible=False,score_delta=0)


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
