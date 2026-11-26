"""Stage 2 M3 preflight: freeze candidates and explicit blockers without opening references."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from .contracts import ContractError


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def _write_jsonl(path, rows):
    with path.open("w", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def _key(record):
    return "|".join((record["dataset"], record["version"], record["record_id"]))


class M3FreezePreflight:
    """Materialize the full denominator and prove which formal locks are still absent."""

    def __init__(self, bundle, *, processor_profile, source_group, budget_seconds,
                 target_yield, frame_kind):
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

    def run(self, output):
        output = Path(output).resolve()
        if any(output.is_relative_to(root) for root in self.bundle.roots()):
            raise ContractError("preflight output must be outside immutable package directories")
        if output.exists():
            raise ContractError("preflight output already exists")
        verification = self.bundle.verify()
        diagnosis = self.bundle.diagnose()
        output.mkdir(parents=True)
        frame, blockers = [], []
        for record, diagnostic in zip(self.bundle.manifest["records"], diagnosis["records"], strict=True):
            reasons = []
            if diagnostic["status"] != "development_io_ready":
                reasons.extend(diagnostic["reason_codes"])
            if diagnostic["identity_bridge_status"] != "declared":
                reasons.append("identity_bridge_not_declared")
            if record.get("independent_reference") is None:
                reasons.append("independent_reference_not_declared")
            if self.frame_kind == "post_development_heldout" and record["exposure"] != "unseen_reserved":
                reasons.append("not_unseen_reserved")
            if self.frame_kind != "post_development_heldout" and record["exposure"] not in {
                    "development_exposed", "synthetic_development"}:
                reasons.append("exposure_outside_requested_frame")
            if self.frame_kind == "natural_stratified" and record["dataset"].casefold().endswith("synth"):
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
            "blocker_counts": dict(Counter(item["blocker_code"] for item in blockers)),
            "locks": locks,
            "status": "ready_to_freeze" if ready >= self.target_yield and all(v == "locked" for v in locks.values())
                      else "blocked_before_formal_freeze",
            "reference_opened": False,
            "production_started": False,
            "qualification": "preflight_only_not_formal_M3_sample_or_quality_acceptance",
        }
        _write_jsonl(output / "frame.jsonl", frame)
        _write_jsonl(output / "blockers.jsonl", blockers)
        _write_json(output / "plan.json", plan)
        return plan
