"""Stage 2 M3 preflight: freeze candidates and explicit blockers without opening references."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from .contracts import ContractError, SHA, read_json
from .registration import audit_registration, record_key


M3_CONFIG_SCHEMA = "paper-d-m3-experiment-config-v1"


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def _write_jsonl(path, rows):
    with path.open("w", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def _key(record):
    return "|".join((record["dataset"], record["version"], record["record_id"]))


def experiment_config_template(bundle, *, processor_profile, source_group, budget_seconds,
                               target_yield, frame_kind):
    """Build a declaration-only formal experiment configuration with closed permissions."""
    return {
        "schema_version": M3_CONFIG_SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "package_id": bundle.package_id,
        "package_manifest_sha256": bundle.manifest_sha256,
        "sample": {
            "frame_kind": frame_kind,
            "selection_status": "preflight_unfrozen",
            "formal_record_keys": [],
        },
        "method": {
            "processor_profile": processor_profile,
            "source_group": source_group,
            "ruleset_id": None,
            "ruleset_sha256": None,
            "implementation_revision": None,
        },
        "budget": {"seconds": budget_seconds, "target_yield": target_yield},
        "permissions": {
            "production_authorized": False,
            "formal_evaluation_authorized": False,
            "training_authorized": False,
            "reference_access": "declaration_only",
            "approver": None,
            "approval_record_sha256": None,
        },
        "qualification": "configuration_template_only_not_formal_freeze_or_run_authorization",
    }


def write_experiment_config_template(bundle, output, **kwargs):
    output = Path(output).resolve()
    if output.exists():
        raise ContractError("M3 experiment configuration output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    value = experiment_config_template(bundle, **kwargs)
    _write_json(output, value)
    return {"ok": True, "output": str(output), "package_id": bundle.package_id,
            "production_authorized": False, "formal_evaluation_authorized": False,
            "reference_opened": False, "qualification": value["qualification"]}


def audit_experiment_config(bundle, config):
    data = read_json(Path(config).resolve()) if not isinstance(config, dict) else config
    if not isinstance(data, dict) or data.get("schema_version") != M3_CONFIG_SCHEMA:
        raise ContractError("unsupported M3 experiment configuration schema")
    if (data.get("package_id") != bundle.package_id
            or data.get("package_manifest_sha256") != bundle.manifest_sha256):
        raise ContractError("M3 experiment configuration package identity mismatch")
    sample, method = data.get("sample"), data.get("method")
    budget, permissions = data.get("budget"), data.get("permissions")
    if not all(isinstance(value, dict) for value in (sample, method, budget, permissions)):
        raise ContractError("M3 experiment configuration sections must be objects")
    if sample.get("frame_kind") not in {
            "natural_stratified", "complex_targeted", "post_development_heldout"}:
        raise ContractError("M3 experiment configuration has invalid frame kind")
    if (not isinstance(sample.get("formal_record_keys"), list)
            or any(not isinstance(key, str) for key in sample["formal_record_keys"])):
        raise ContractError("M3 formal_record_keys must be a list")
    if type(budget.get("seconds")) is not int or budget["seconds"] <= 0:
        raise ContractError("M3 budget seconds must be positive")
    if type(budget.get("target_yield")) is not int or budget["target_yield"] <= 0:
        raise ContractError("M3 target yield must be positive")
    if permissions.get("training_authorized") is not False:
        raise ContractError("M3 configuration cannot grant training authorization")
    if permissions.get("reference_access") != "declaration_only":
        raise ContractError("M3 configuration cannot open independent reference content")
    blockers = []
    expected_keys = {record_key(row) for row in bundle.manifest["records"]}
    records_by_key = {record_key(row): row for row in bundle.manifest["records"]}
    selected = sample["formal_record_keys"]
    if (sample.get("selection_status") != "formally_frozen" or not selected
            or len(selected) != len(set(selected)) or not set(selected) <= expected_keys):
        blockers.append("formal_sample_not_frozen")
    elif (sample["frame_kind"] == "post_development_heldout"
          and any(records_by_key[key].get("exposure") != "unseen_reserved" for key in selected)):
        blockers.append("formal_sample_contains_development_exposed_records")
    elif any(records_by_key[key].get("external_assets") is True
             or not records_by_key[key].get("asset_ids") for key in selected):
        blockers.append("formal_sample_contains_unmaterialized_records")
    if not isinstance(method.get("ruleset_id"), str) or not method["ruleset_id"].strip():
        blockers.append("ruleset_id_not_locked")
    if not isinstance(method.get("ruleset_sha256"), str) or not SHA.fullmatch(method["ruleset_sha256"]):
        blockers.append("ruleset_sha256_not_locked")
    if (not isinstance(method.get("implementation_revision"), str)
            or not method["implementation_revision"].strip()):
        blockers.append("implementation_revision_not_locked")
    approval_sha = permissions.get("approval_record_sha256")
    if (permissions.get("production_authorized") is not True
            or not isinstance(permissions.get("approver"), str)
            or not permissions["approver"].strip()
            or not isinstance(approval_sha, str) or not SHA.fullmatch(approval_sha)):
        blockers.append("production_permission_not_granted")
    if permissions.get("formal_evaluation_authorized") is not True:
        blockers.append("formal_evaluation_permission_not_granted")
    return {
        "ok": True, "schema_version": "paper-d-m3-experiment-config-audit-v1",
        "package_id": bundle.package_id, "frame_kind": sample["frame_kind"],
        "processor_profile": method.get("processor_profile"),
        "source_group": method.get("source_group"),
        "budget_seconds": budget["seconds"], "target_yield": budget["target_yield"],
        "formal_record_count": len(selected), "blocker_codes": blockers,
        "ready_for_formal_freeze": not blockers,
        "production_authorized": permissions.get("production_authorized") is True,
        "formal_evaluation_authorized": permissions.get("formal_evaluation_authorized") is True,
        "training_authorized": False, "reference_opened": False,
        "qualification": "configuration_audit_only_not_formal_run_authorization",
    }


class M3FreezePreflight:
    """Materialize the full denominator and prove which formal locks are still absent."""

    def __init__(self, bundle, *, processor_profile, source_group, budget_seconds,
                 target_yield, frame_kind, registration=None, experiment_config=None):
        if frame_kind not in {"natural_stratified", "complex_targeted", "post_development_heldout"}:
            raise ValueError("unsupported M3 frame kind")
        if type(budget_seconds) is not int or budget_seconds <= 0:
            raise ValueError("budget_seconds must be a positive integer")
        if type(target_yield) is not int or target_yield <= 0:
            raise ValueError("target_yield must be a positive integer")
        self.bundle = bundle
        self.profile = processor_profile
        self.source_group = source_group
        self.budget_seconds = budget_seconds
        self.target_yield = target_yield
        self.frame_kind = frame_kind
        self.registration = registration
        self.experiment_config = experiment_config

    def run(self, output):
        output = Path(output).resolve()
        if any(output.is_relative_to(root) for root in self.bundle.roots()):
            raise ContractError("preflight output must be outside immutable package directories")
        if output.exists():
            raise ContractError("preflight output already exists")
        verification = self.bundle.verify(sealed_references=True)
        registration = audit_registration(self.bundle, self.registration) if self.registration else None
        configuration = (audit_experiment_config(self.bundle, self.experiment_config)
                         if self.experiment_config else None)
        if configuration is not None:
            expected = (self.frame_kind, self.profile, self.source_group,
                        self.budget_seconds, self.target_yield)
            actual = (configuration["frame_kind"], configuration["processor_profile"],
                      configuration["source_group"], configuration["budget_seconds"],
                      configuration["target_yield"])
            if actual != expected:
                raise ContractError("M3 experiment configuration differs from preflight arguments")
        output.mkdir(parents=True)
        frame, blockers = [], []
        file_status = {row["asset_id"]: row["status"] for row in verification["files"]}
        for record in self.bundle.manifest["records"]:
            reasons = []
            if record.get("external_assets") is True or not record["asset_ids"]:
                reasons.append("candidate_payload_not_materialized")
            if record["held"]:
                reasons.append("record_held")
            if not any(self.bundle.files[key]["role"] == "input" for key in record["asset_ids"]):
                reasons.append("source_input_not_declared")
            for key in record["asset_ids"]:
                asset = self.bundle.files[key]
                if asset["role"] == "reference":
                    continue
                if file_status[key] != "ok":
                    reasons.append("asset_file_" + file_status[key])
                if asset["held"] or asset["rights_status"] != "cleared_for_team":
                    reasons.append("asset_rights_or_hold_unresolved")
                if self.frame_kind == "post_development_heldout" and asset["exposure"] != "unseen_reserved":
                    reasons.append("asset_not_unseen_reserved")
            registered = registration["records"].get(record_key(record)) if registration else None
            isolation = registered["isolation_status"] if registered else None
            if isolation == "metadata_only":
                reasons.append("metadata_only_not_production_input")
            bridge_declared = bool(registered and registered["identity_bridge_declared"])
            reference_declared = bool(registered and registered["independent_reference_declared"])
            if not bridge_declared:
                reasons.append("identity_bridge_not_declared")
            if not reference_declared:
                reasons.append("independent_reference_not_declared")
            if self.frame_kind == "post_development_heldout" and record["exposure"] != "unseen_reserved":
                reasons.append("not_unseen_reserved")
            if record["exposure"] == "unknown":
                reasons.append("exposure_outside_requested_frame")
            if self.frame_kind == "natural_stratified" and (
                    record["dataset"].casefold().endswith("synth")
                    or record["exposure"] == "synthetic_development"):
                reasons.append("synthetic_not_natural_frame")
            reasons = list(dict.fromkeys(reasons))
            status = "freeze_ready" if not reasons else "blocked"
            row = {
                "record_key": _key(record), "record_id": record["record_id"],
                "dataset": record["dataset"], "version": record["version"],
                "unit": record["unit"], "section": record["section"], "split": record["split"],
                "exposure": record["exposure"], "held": record["held"],
                "frame_kind": self.frame_kind, "status": status, "blocker_codes": reasons,
                "asset_sha256": sorted(self.bundle.files[a]["sha256"] for a in record["asset_ids"]),
                "isolation_status": isolation,
                "production_queue_status": ("excluded_metadata_only" if isolation == "metadata_only"
                                            else "blocked" if reasons else "candidate_after_freeze"),
                "reference_opened": False,
            }
            frame.append(row)
            for reason in reasons:
                blockers.append({"record_key": row["record_key"], "record_id": row["record_id"],
                                 "blocker_code": reason})
        frame_sha = hashlib.sha256(b"".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf8") + b"\n"
            for row in frame)).hexdigest()
        locks = {
            "frame": "locked" if frame else "missing",
            "input_sha": "locked" if verification["ok"] else "blocked",
            "processor_profile": "locked",
            "source_group": "locked",
            "budget": "locked",
            "target_yield": "locked",
            "independent_reference": "missing" if any(
                "independent_reference_not_declared" in row["blocker_codes"] for row in frame) else "locked",
            "identity_bridge": "missing" if any(
                "identity_bridge_not_declared" in row["blocker_codes"] for row in frame) else "locked",
            "formal_sample": ("locked" if configuration and not any(
                code.startswith("formal_sample_") for code in configuration["blocker_codes"]) else "missing"),
            "ruleset": ("locked" if configuration and not any(code.startswith("ruleset_")
                        for code in configuration["blocker_codes"]) else "missing"),
            "implementation_version": ("locked" if configuration and
                "implementation_revision_not_locked" not in configuration["blocker_codes"] else "missing"),
            "permissions": ("locked" if configuration and not any(code.endswith("permission_not_granted")
                            for code in configuration["blocker_codes"]) else "missing"),
        }
        ready = sum(row["status"] == "freeze_ready" for row in frame)
        plan = {
            "schema_version": "paper-d-m3-freeze-preflight-v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "package_id": self.bundle.package_id,
            "package_manifest_sha256": self.bundle.manifest_sha256,
            "frame_kind": self.frame_kind, "frame_sha256": frame_sha,
            "processor_profile": self.profile, "source_group": self.source_group,
            "budget_seconds": self.budget_seconds, "target_yield": self.target_yield,
            "record_count": len(frame), "freeze_ready_count": ready,
            "blocked_count": len(frame) - ready,
            "production_queue_counts": dict(Counter(row["production_queue_status"] for row in frame)),
            "blocker_counts": dict(Counter(item["blocker_code"] for item in blockers)),
            "configuration_blockers": (configuration["blocker_codes"] if configuration else
                                        ["experiment_configuration_not_provided"]),
            "locks": locks,
            "status": "ready_to_freeze" if ready >= self.target_yield and all(v == "locked" for v in locks.values())
                      and configuration and not configuration["blocker_codes"]
                      else "blocked_before_formal_freeze",
            "reference_opened": False,
            "registration_audited": registration is not None,
            "experiment_configuration_audited": configuration is not None,
            "formal_evaluation_authorized": bool(configuration and
                                                   configuration["formal_evaluation_authorized"]),
            "production_started": False,
            "qualification": "preflight_only_not_formal_M3_sample_or_quality_acceptance",
        }
        _write_jsonl(output / "frame.jsonl", frame)
        _write_jsonl(output / "blockers.jsonl", blockers)
        _write_json(output / "plan.json", plan)
        return plan
