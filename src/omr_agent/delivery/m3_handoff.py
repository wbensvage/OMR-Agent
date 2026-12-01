"""M3 ruleset, handoff and holdout-overlap declarations without formal execution."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from .contracts import ContractError

RULESET_SCHEMA = "paper-d-m3-ruleset-v1"
HANDOFF_SCHEMA = "paper-d-m3-authority-handoff-v1"
PART1_CONTRACT_FILES = (
    "docs/paper_d/knowledge_contract.md",
    "docs/paper_a/knowledge_inventory.json",
    "src/omr_agent/data/pdmx_knowledge.py",
)


def _canonical_sha(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf8")
    return hashlib.sha256(raw).hexdigest()


def _write_new_json(path, value):
    path = Path(path).resolve()
    if path.exists():
        raise ContractError("M3 handoff output already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return path


def _part1_contract(repository_root, baseline_commit):
    if not isinstance(baseline_commit, str) or len(baseline_commit) != 40:
        raise ContractError("Part 1 baseline must be a full 40-character commit")
    try:
        int(baseline_commit, 16)
    except ValueError as error:
        raise ContractError("Part 1 baseline must be hexadecimal") from error
    root = Path(repository_root).resolve()
    files = {}
    for relative in PART1_CONTRACT_FILES:
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ContractError(f"Missing Part 1 contract file: {relative}")
        try:
            frozen = subprocess.run(
                ["git", "--no-replace-objects", "show", f"{baseline_commit}:{relative}"],
                cwd=root, capture_output=True, check=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError) as error:
            raise ContractError("Part 1 baseline commit/file is unavailable") from error
        current = path.read_bytes()
        if current.replace(b"\r\n", b"\n") != frozen.replace(b"\r\n", b"\n"):
            raise ContractError(f"Part 1 contract differs from baseline: {relative}")
        files[relative] = {"sha256": hashlib.sha256(current).hexdigest(),
                           "git_blob_sha256": hashlib.sha256(frozen).hexdigest(),
                           "comparison": "LF_normalized_text_equal"}
    return {"baseline_commit": baseline_commit, "contract_files": files}


def ruleset_manifest(*, profile, source_group, enable_structural=False,
                     enable_spelling=False, enable_decoration_aliases=False,
                     enable_letter_decorations=False, part1_baseline=None,
                     repository_root=None):
    from omr_agent.data import pdmx_processor
    from omr_agent.rules.registry import REGISTRY

    flags = {
        "enable_structural": enable_structural,
        "enable_spelling": enable_spelling,
        "enable_decoration_aliases": enable_decoration_aliases,
        "enable_letter_decorations": enable_letter_decorations,
    }
    if any(type(value) is not bool for value in flags.values()):
        raise TypeError("ruleset flags must be boolean")
    selected = pdmx_processor.select_rules(
        profile, source_group=source_group, enable_structural=enable_structural)
    rules = []
    for rule_id in selected:
        rule = REGISTRY[rule_id]
        row = {name: getattr(rule, name) for name in
               ("id", "source", "layer", "kind", "description")}
        if hasattr(rule, "pattern"):
            row.update(pattern=rule.pattern, replacement=rule.replacement)
        rules.append(row)
    optional = [
        {"id": "F01", "enabled": enable_spelling,
         "name": "explicit_integer_half_length", "gate": "dual_reader_raw9"},
        {"id": "F02", "enabled": enable_decoration_aliases,
         "name": "project_decoration_aliases", "gate": "dual_reader_raw9"},
        {"id": "F03", "enabled": enable_letter_decorations,
         "name": "protected_letter_decorations", "gate": "dual_reader_raw9_plus_drawing"},
    ]
    implementation = {
        name: {"sha256": row["sha256"]}
        for name, row in pdmx_processor.implementation_manifest().items()
    }
    declaration = {
        "schema_version": RULESET_SCHEMA,
        "profile": profile,
        "source_group": source_group,
        "flags": flags,
        "reader_versions": ["v238", "v245"],
        "reader_field_gate": list(pdmx_processor.FIELDS),
        "rules": rules,
        "optional_spelling_rules": optional,
        "implementation_files": implementation,
        "formal_status": "candidate_not_frozen",
        "training_eligible": False,
        "evaluation_eligible": False,
        "limits": [
            "development reader preservation is not source/PDF correctness",
            "formal use requires a separately frozen M3 configuration and authority approval",
        ],
    }
    if part1_baseline is not None:
        if repository_root is None:
            repository_root = Path(__file__).resolve().parents[3]
        declaration["part1_semantic_contract"] = _part1_contract(
            repository_root, part1_baseline)
    value = dict(declaration)
    value["ruleset_sha256"] = _canonical_sha(declaration)
    value["created_at"] = datetime.now(timezone.utc).isoformat()
    return value


def write_ruleset_manifest(output, **kwargs):
    value = ruleset_manifest(**kwargs)
    path = _write_new_json(output, value)
    return {"ok": True, "output": str(path), "ruleset_sha256": value["ruleset_sha256"],
            "rule_count": len(value["rules"]),
            "enabled_optional_rule_count": sum(row["enabled"] for row in value["optional_spelling_rules"]),
            "formal_status": value["formal_status"], "production_started": False}


def authority_handoff_template():
    return {
        "schema_version": HANDOFF_SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "identity_bridge_authority": {
            "owner": None, "contact_or_role": None, "records_expected": None,
            "required_evidence": ["source_asset_sha256", "abc_asset_sha256",
                                  "page_staff_measure_anchor", "mapping_basis", "confirmation_date"],
            "status": "awaiting_authority",
        },
        "unseen_reserved_package": {
            "package_path": None, "package_id": None, "manifest_sha256": None,
            "never_used_in_development_attestation": None,
            "exposure_sources_to_compare": [], "status": "not_delivered",
        },
        "independent_reference": {
            "authority": None, "custodian": None, "scope": None,
            "reference_sha256": None, "frozen_before_run": None,
            "operator_blinded": None, "content_opened_by_production_operator": False,
            "status": "not_declared",
        },
        "experiment_decisions": {
            "natural_stratified_target": None, "complex_targeted_target": None,
            "post_development_heldout_target": None, "budget_seconds": None,
            "target_yield": None, "approved_ruleset_sha256": None,
        },
        "permissions": {
            "production_authorized": False, "formal_evaluation_authorized": False,
            "training_authorized": False, "approver": None,
            "approval_record_sha256": None,
        },
        "handoff_acceptance": {
            "identity_bridge_complete": False, "holdout_overlap_audit_passed": False,
            "reference_declaration_complete": False, "budget_approved": False,
            "ruleset_approved": False, "permissions_approved": False,
        },
        "qualification": "human_authority_input_template_not_formal_authorization",
    }


def write_authority_handoff_template(output):
    value = authority_handoff_template()
    path = _write_new_json(output, value)
    return {"ok": True, "output": str(path), "production_authorized": False,
            "formal_evaluation_authorized": False, "training_authorized": False,
            "qualification": value["qualification"]}


def _provenance(record):
    names = ("source_revision", "source_shard", "source_row")
    return tuple(record.get(name) for name in names) if all(name in record for name in names) else None


def audit_holdout_overlap(candidate, exposed_bundles):
    """Reject exact identifiers, assets and source rows already present in development bundles."""
    exposed_keys, exposed_ids, exposed_shas, exposed_provenance = set(), set(), set(), set()
    sources = []
    for bundle in exposed_bundles:
        sources.append({"package_id": bundle.package_id,
                        "manifest_sha256": bundle.manifest_sha256,
                        "record_count": len(bundle.manifest["records"])})
        for record in bundle.manifest["records"]:
            exposed_keys.add((record["dataset"], record["version"], record["record_id"]))
            exposed_ids.add(record["record_id"])
            provenance = _provenance(record)
            if provenance is not None:
                exposed_provenance.add(provenance)
        exposed_shas.update(row["sha256"] for row in bundle.files.values())
    records, blockers = [], []
    for record in candidate.manifest["records"]:
        key = (record["dataset"], record["version"], record["record_id"])
        reasons = []
        if record.get("exposure") != "unseen_reserved":
            reasons.append("candidate_not_declared_unseen_reserved")
        if record.get("external_assets") is True or not record.get("asset_ids"):
            reasons.append("candidate_payload_not_materialized")
        if key in exposed_keys:
            reasons.append("exact_record_key_seen_in_development")
        if record["record_id"] in exposed_ids:
            reasons.append("record_id_seen_in_development")
        provenance = _provenance(record)
        if provenance is not None and provenance in exposed_provenance:
            reasons.append("source_row_seen_in_development")
        asset_shas = sorted(candidate.files[asset]["sha256"] for asset in record["asset_ids"])
        if set(asset_shas) & exposed_shas:
            reasons.append("asset_sha_seen_in_development")
        reasons = list(dict.fromkeys(reasons))
        status = "overlap_clear_preflight" if not reasons else "blocked"
        row = {"record_key": "|".join(key), "record_id": record["record_id"],
               "status": status, "blocker_codes": reasons, "asset_sha256": asset_shas}
        records.append(row)
        blockers.extend({"record_key": row["record_key"], "blocker_code": reason}
                        for reason in reasons)
    verification = candidate.verify(sealed_references=True)
    if not verification["ok"]:
        blockers.append({"record_key": None, "blocker_code": "candidate_file_integrity_failed"})
    clear = sum(row["status"] == "overlap_clear_preflight" for row in records)
    return {
        "ok": True, "schema_version": "paper-d-m3-holdout-overlap-audit-v1",
        "candidate_package_id": candidate.package_id,
        "candidate_manifest_sha256": candidate.manifest_sha256,
        "exposure_sources": sources, "record_count": len(records),
        "overlap_clear_count": clear, "blocked_count": len(records) - clear,
        "blocker_count": len(blockers), "blockers": blockers, "records": records,
        "candidate_integrity_ok": verification["ok"],
        "status": "overlap_clear_preflight" if clear == len(records) and verification["ok"]
                  else "blocked_possible_development_leakage",
        "formal_holdout_accepted": False, "reference_opened": False,
        "qualification": "exact_overlap_preflight_not_semantic_near_duplicate_or_formal_holdout_acceptance",
    }
