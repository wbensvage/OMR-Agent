"""Aggregate immutable M3 preflight plans without reopening source payloads."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from .contracts import ContractError


def aggregate_preflights(inputs, output):
    plans = []
    for item in inputs:
        path = Path(item).resolve()
        if path.name != "plan.json":
            raise ContractError("M3 summary inputs must be plan.json files")
        if not path.is_file():
            raise ContractError("M3 plan is missing")
        plan = json.loads(path.read_text(encoding="utf8"))
        if plan.get("schema_version") != "paper-d-m3-freeze-preflight-v1":
            raise ContractError("unsupported M3 plan schema")
        plan["plan_path"] = str(path)
        plans.append(plan)
    if not plans:
        raise ContractError("at least one M3 plan is required")
    output = Path(output).resolve()
    if output.exists():
        raise ContractError("M3 summary output already exists")
    blocker_counts = Counter()
    frame_counts = Counter()
    for plan in plans:
        blocker_counts.update(plan.get("blocker_counts", {}))
        frame_counts.update({plan["frame_kind"]: plan["record_count"]})
    summary = {
        "schema_version": "paper-d-m3-preflight-summary-v1",
        "plan_count": len(plans),
        "package_ids": [plan["package_id"] for plan in plans],
        "record_count": sum(plan["record_count"] for plan in plans),
        "freeze_ready_count": sum(plan["freeze_ready_count"] for plan in plans),
        "blocked_count": sum(plan["blocked_count"] for plan in plans),
        "blocker_counts": dict(blocker_counts),
        "frame_record_counts": dict(frame_counts),
        "reference_opened": any(plan.get("reference_opened") for plan in plans),
        "production_started": any(plan.get("production_started") for plan in plans),
        "formal_freeze_ready": all(plan["status"] == "ready_to_freeze" for plan in plans),
        "status": "ready_to_freeze" if all(plan["status"] == "ready_to_freeze" for plan in plans)
                  else "blocked_before_formal_freeze",
        "qualification": "aggregate_preflight_only_not_formal_M3_sample_or_quality_acceptance",
        "plans": plans,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return summary
