"""Reproducible synthetic capability matrix for the frozen development processor."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

from .contracts import ContractError


BASE = "X:1\nM:4/4\nL:1/4\nK:C\nV:1\n"
CASES = (
    ("R21_positive", "R21", BASE + "C !courtesy! D E F|\n", False, "accepted_change"),
    ("R21_protected_text", "R21", BASE + '"!courtesy!" C D E F| % !courtesy!\n', False, "unchanged_control"),
    ("S21_boundary", "S21", BASE + "C)- D E F|\n", False, "held_change"),
    ("S22_positive", "S22", BASE + "C !8va)!) D E F|\n", False, "accepted_change"),
    ("S24_boundary", "S24", BASE + "C !8va)!- D E F|\n", False, "held_change"),
    ("R51_positive_candidate", "R51", "X:1\n%%score {* 1 | 2 }\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:2 bass\nV:1\nC4 | C4 | D4 |\nV:2\nC,4 | x2 | D,4 |\n", True, "held_change"),
    ("R51_visible_rest_control", "R51", "X:1\n%%score {* 1 | 2 }\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:2 bass\nV:1\nC4 | C4 | D4 |\nV:2\nC,4 | z2 | D,4 |\n", True, "unchanged_control"),
)


def _sha(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


class CapabilityMatrixRun:
    def __init__(self, *, source_group, profile):
        self.source_group = source_group
        self.profile = profile

    def run(self, output):
        output = Path(output).resolve()
        if output.exists():
            raise ContractError("capability output already exists")
        from omr_agent.data.pdmx_processor import implementation_manifest, process
        output.mkdir(parents=True)
        rows = []
        for case_id, target_rule, text, structural, expected in CASES:
            result = process(text, self.source_group, enable_structural=structural, profile=self.profile)
            logs = [row for row in result["rules"] if row["rule"] == target_rule]
            target_status = logs[0]["status"] if logs else "not_executed"
            changed = result["C2"] != result["C0"]
            observed = ("accepted_change" if changed and target_status.startswith("reader_checked")
                        else "held_change" if target_status == "held"
                        else "unchanged_control" if not changed and target_status == "unchanged"
                        else "other")
            row = {"case_id": case_id, "target_rule": target_rule, "expected": expected,
                   "observed": observed, "pass": observed == expected,
                   "input_sha256": _sha(result["C0"]), "output_sha256": _sha(result["C2"]),
                   "changed": changed, "reader_preserved": result["reader_preserved"],
                   "target_logs": logs, "rollback_sha256": _sha(result["C0"]),
                   "rollback_available": True}
            rows.append(row)
            directory = output / case_id
            directory.mkdir()
            (directory / "C0.abc").write_text(result["C0"], encoding="utf8")
            (directory / "C2.abc").write_text(result["C2"], encoding="utf8")
            (directory / "result.json").write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        with (output / "matrix.jsonl").open("w", encoding="utf8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        report = {"schema_version": "paper-d-processor-capability-matrix-v1",
                  "profile": self.profile, "source_group": self.source_group,
                  "case_count": len(rows), "passed_count": sum(row["pass"] for row in rows),
                  "outcome_counts": dict(Counter(row["observed"] for row in rows)),
                  "rule_counts": dict(Counter(row["target_rule"] for row in rows)),
                  "implementation": implementation_manifest(),
                  "status": "complete" if all(row["pass"] for row in rows) else "failed",
                  "scope": "synthetic_positive_negative_boundary_capability_not_natural_yield"}
        (output / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        return report
