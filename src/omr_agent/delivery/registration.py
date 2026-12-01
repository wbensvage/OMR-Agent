"""Auditable M3 declarations without opening independent reference content."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path

from .contracts import ContractError, SHA, read_json

SCHEMA = "paper-d-m3-registration-v1"
BRIDGE_SCHEMA = "paper-d-identity-bridge-v1"
REFERENCE_SCHEMA = "paper-d-independent-reference-declaration-v1"
ISOLATION = {"development_only", "metadata_only", "unseen_reserved"}
READER_FIELDS = ("pitched_events", "per_note_voices", "rests", "ties_and_notation",
                 "directions", "clefs", "key_meter_attributes", "barlines_harmony",
                 "part_metadata")


def record_key(record):
    return "|".join((record["dataset"], record["version"], record["record_id"]))


def expected_isolation(record):
    if record.get("external_assets") is True or not record.get("asset_ids"):
        return "metadata_only"
    if record["exposure"] == "unseen_reserved":
        return "unseen_reserved"
    if record.get("external_assets") is True or "smoke" not in record:
        return "metadata_only"
    return "development_only"


def registration_template(bundle):
    rows = []
    for record in bundle.manifest["records"]:
        assets = []
        for asset_id in record["asset_ids"]:
            item = bundle.files[asset_id]
            assets.append({"asset_id": asset_id, "role": item["role"],
                           "sha256": item["sha256"], "path": item["path"]})
        source = next((row for row in assets if row["role"] == "input"), None)
        abc = next((row for row in assets if row["role"] == "development_label"), None)
        rows.append({
            "record_key": record_key(record),
            "record_id": record["record_id"],
            "isolation_status": expected_isolation(record),
            "formal_training_eligible": False,
            "formal_evaluation_eligible": False,
            "observed_assets": assets,
            "identity_bridge": {
                "schema_version": BRIDGE_SCHEMA,
                "status": "missing",
                "source_asset_sha256": source["sha256"] if source else None,
                "abc_asset_sha256": abc["sha256"] if abc else None,
                "reader_field_mappings": [{
                    "field": field, "status": "unresolved",
                    "source_anchor": None, "authority": None,
                } for field in READER_FIELDS],
                "authority": None,
            },
            "independent_reference": {
                "schema_version": REFERENCE_SCHEMA,
                "status": "missing",
                "reference_sha256": None,
                "scope": None,
                "authority": None,
                "custodian": None,
                "frozen_before_run": False,
                "operator_blinded": False,
                "declaration_only": True,
                "content_opened": False,
            },
        })
    return {
        "schema_version": SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "package_id": bundle.package_id,
        "package_manifest_sha256": bundle.manifest_sha256,
        "records": rows,
        "qualification": "registration_template_only_not_formal_freeze_or_evaluation_authorization",
    }


def write_registration_template(bundle, output):
    output = Path(output).resolve()
    if output.exists():
        raise ContractError("registration output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    value = registration_template(bundle)
    output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return {"ok": True, "output": str(output), "record_count": len(value["records"]),
            "package_id": bundle.package_id, "reference_opened": False,
            "qualification": value["qualification"]}


def enrich_development_evidence(bundle, registration, run, output):
    """Attach C0-to-reader evidence while keeping image/PDF authority unresolved."""
    audit = audit_registration(bundle, registration)
    source = read_json(Path(registration).resolve())
    value = deepcopy(source)
    output = Path(output).resolve()
    run = Path(run).resolve()
    if output.exists():
        raise ContractError("enriched registration output already exists")
    run_summary = read_json(run / "run.json")
    if (run_summary.get("status") != "complete" or run_summary.get("training_eligible") is not False
            or run_summary.get("evaluation_eligible") is not False):
        raise ContractError("development evidence run is incomplete or exceeds allowed scope")
    rows = {row["record_key"]: row for row in value["records"]}
    result_paths = sorted((run / "results").glob("*/result.json"))
    expected = {key for key, row in audit["records"].items()
                if row["isolation_status"] == "development_only"}
    covered = set()
    field_evidence = 0
    for path in result_paths:
        result = read_json(path)
        key = result.get("record_key")
        if key not in expected or key in covered:
            raise ContractError("development evidence contains unknown or duplicate record")
        if (result.get("qualification_status") != "development_only"
                or result.get("validation_status") != "pass"):
            raise ContractError(f"development evidence {key}: result is not development-only pass")
        row = rows[key]
        bridge = row["identity_bridge"]
        if result.get("c0_sha256") != bridge.get("abc_asset_sha256"):
            raise ContractError(f"development evidence {key}: C0 SHA differs from registered ABC")
        processor = result.get("processor_result", {})
        task = processor.get("task", {})
        if task.get("image") is not None or task.get("binding_state") != "declared_unverified":
            raise ContractError(f"development evidence {key}: image authority boundary changed")
        baseline = processor.get("baseline_readers", {})
        final = processor.get("final_readers", {})
        for mapping in bridge["reader_field_mappings"]:
            field = mapping["field"]
            signatures = []
            for version in ("v238", "v245"):
                before = baseline.get(version, {}).get("field_signatures", {}).get(field)
                after = final.get(version, {}).get("field_signatures", {}).get(field)
                if not isinstance(before, dict) or before != after:
                    raise ContractError(f"development evidence {key}: reader field differs for {field}")
                signatures.append({"reader_version": version, **before})
            mapping["development_reader_evidence"] = {
                "status": "verified_c1_to_c2_only",
                "result_path": str(path),
                "c0_sha256": result["c0_sha256"],
                "c2_sha256": result["c2_sha256"],
                "task_sha256": processor.get("task_sha256"),
                "field_signatures": signatures,
                "image_or_pdf_authority_established": False,
            }
            field_evidence += 1
        covered.add(key)
    if covered != expected:
        raise ContractError("development evidence does not cover all development-only records")
    value["development_evidence"] = {
        "run_path": str(run), "run_configuration_sha256": run_summary["configuration_sha256"],
        "record_count": len(covered), "reader_field_evidence_count": field_evidence,
        "scope": "C0_to_C2_reader_preservation_only_not_image_or_pdf_identity_authority",
    }
    value["qualification"] = "development_reader_evidence_only_identity_bridge_and_reference_still_unresolved"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return {"ok": True, "output": str(output), "record_count": len(covered),
            "reader_field_evidence_count": field_evidence, "identity_bridge_declared": False,
            "reference_opened": False, "production_started": False,
            "qualification": value["qualification"]}


def _nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"registration {name}: expected nonempty string")


def _sha(value, name):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ContractError(f"registration {name}: invalid sha256")


def _validate_bridge(value, key):
    if not isinstance(value, dict) or value.get("schema_version") != BRIDGE_SCHEMA:
        raise ContractError(f"registration {key}: invalid identity bridge schema")
    if value.get("status") not in {"missing", "declared"}:
        raise ContractError(f"registration {key}: invalid identity bridge status")
    if value["status"] == "missing":
        return False
    _sha(value.get("source_asset_sha256"), "source_asset_sha256")
    _sha(value.get("abc_asset_sha256"), "abc_asset_sha256")
    _nonempty(value.get("authority"), "identity bridge authority")
    mappings = value.get("reader_field_mappings")
    if not isinstance(mappings, list) or not mappings:
        raise ContractError(f"registration {key}: reader field mappings are required")
    fields = set()
    for mapping in mappings:
        if not isinstance(mapping, dict):
            raise ContractError(f"registration {key}: invalid reader field mapping")
        for name in ("field", "source_anchor", "authority"):
            _nonempty(mapping.get(name), f"reader mapping {name}")
        if mapping.get("status") not in {"verified", "not_applicable"}:
            raise ContractError(f"registration {key}: reader mapping is not resolved")
        if mapping["field"] in fields:
            raise ContractError(f"registration {key}: duplicate reader field")
        fields.add(mapping["field"])
    if fields != set(READER_FIELDS):
        raise ContractError(f"registration {key}: all nine reader fields must be resolved")
    return True


def _validate_reference(value, key):
    if not isinstance(value, dict) or value.get("schema_version") != REFERENCE_SCHEMA:
        raise ContractError(f"registration {key}: invalid independent reference schema")
    if value.get("declaration_only") is not True or value.get("content_opened") is not False:
        raise ContractError(f"registration {key}: reference content must remain unopened")
    if value.get("status") not in {"missing", "declared"}:
        raise ContractError(f"registration {key}: invalid independent reference status")
    if value["status"] == "missing":
        return False
    _sha(value.get("reference_sha256"), "reference_sha256")
    for name in ("scope", "authority", "custodian"):
        _nonempty(value.get(name), f"independent reference {name}")
    if value.get("frozen_before_run") is not True or value.get("operator_blinded") is not True:
        raise ContractError(f"registration {key}: independent reference separation is incomplete")
    return True


def audit_registration(bundle, registration):
    data = read_json(Path(registration).resolve()) if not isinstance(registration, dict) else registration
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA:
        raise ContractError("unsupported M3 registration schema")
    if data.get("package_id") != bundle.package_id or data.get("package_manifest_sha256") != bundle.manifest_sha256:
        raise ContractError("registration package identity or manifest SHA mismatch")
    rows = data.get("records")
    if not isinstance(rows, list):
        raise ContractError("registration records must be a list")
    expected = {record_key(row): row for row in bundle.manifest["records"]}
    by_key = {}
    bridge_counts, reference_counts, isolation_counts = Counter(), Counter(), Counter()
    for row in rows:
        if not isinstance(row, dict) or row.get("record_key") not in expected:
            raise ContractError("registration contains an unknown record")
        key = row["record_key"]
        if key in by_key:
            raise ContractError("registration contains a duplicate record")
        source = expected[key]
        isolation = row.get("isolation_status")
        if isolation not in ISOLATION or isolation != expected_isolation(source):
            raise ContractError(f"registration {key}: isolation status mismatch")
        if row.get("formal_training_eligible") is not False or row.get("formal_evaluation_eligible") is not False:
            raise ContractError(f"registration {key}: template cannot grant formal eligibility")
        bridge = _validate_bridge(row.get("identity_bridge"), key)
        reference = _validate_reference(row.get("independent_reference"), key)
        if row.get("record_id") != source["record_id"]:
            raise ContractError(f"registration {key}: record ID differs")
        if bridge:
            assets = [bundle.files[asset] for asset in source["asset_ids"]]
            declared = row["identity_bridge"]
            source_shas = {asset["sha256"] for asset in assets if asset["role"] == "input"}
            candidate_shas = {asset["sha256"] for asset in assets
                              if asset["role"] in {"input", "development_label"}}
            if (declared["source_asset_sha256"] not in source_shas
                    or declared["abc_asset_sha256"] not in candidate_shas):
                raise ContractError(f"registration {key}: bridge SHA/role not bound to record assets")
        row = dict(row, identity_bridge_declared=bridge, independent_reference_declared=reference)
        by_key[key] = row
        bridge_counts["declared" if bridge else "missing"] += 1
        reference_counts["declared" if reference else "missing"] += 1
        isolation_counts[isolation] += 1
    if set(by_key) != set(expected):
        raise ContractError("registration does not cover the full package denominator")
    return {
        "ok": True, "schema_version": "paper-d-m3-registration-audit-v1",
        "package_id": bundle.package_id, "record_count": len(by_key),
        "identity_bridge_counts": dict(bridge_counts),
        "independent_reference_counts": dict(reference_counts),
        "isolation_counts": dict(isolation_counts), "reference_opened": False,
        "records": by_key,
        "qualification": "declaration_audit_only_not_reference_content_or_formal_evaluation",
    }
