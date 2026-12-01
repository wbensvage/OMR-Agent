"""Read-only package inventory with complete file-status accounting."""
from __future__ import annotations

from collections import Counter
import hashlib
import os
from pathlib import Path

from .contracts import ContractError, RESERVED_SPLITS, contained, read_json, validate_manifest

CHUNK_BYTES = 1024 * 1024


def file_digest(path: Path):
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK_BYTES), b""):
            digest.update(block)
            count += len(block)
    return digest.hexdigest(), count


class Bundle:
    """A package root plus explicitly hash-bound sibling dependencies."""

    def __init__(self, root, *, data_root=None, ancestry=()):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ContractError("package root is not a directory")
        self.data_root = Path(data_root).resolve() if data_root else self.root.parent
        manifest_path = contained(self.root, "manifest.json")
        self.manifest, self.manifest_bytes = read_json(manifest_path, with_bytes=True)
        validate_manifest(self.manifest)
        self.manifest_sha256 = hashlib.sha256(self.manifest_bytes).hexdigest()
        self.package_id = self.manifest["package_id"]
        if self.package_id in ancestry:
            raise ContractError("cyclic package dependencies")
        self.ancestry = (*ancestry, self.package_id)
        if len(self.ancestry) > 16:
            raise ContractError("package dependency depth exceeds 16")
        self.files = {row["asset_id"]: row for row in self.manifest["files"]}
        self.declarations = {d["package_id"]: d for d in self.manifest.get("dependencies", [])}
        self._dependencies = {}

    def dependency(self, package_id):
        if package_id not in self.declarations:
            raise ContractError("undeclared blob package")
        if package_id not in self._dependencies:
            directory = contained(self.data_root, package_id)
            bundle = Bundle(directory, data_root=self.data_root, ancestry=self.ancestry)
            binding = self.declarations[package_id]
            if bundle.package_id != package_id or bundle.manifest_sha256 != binding["manifest_sha256"]:
                raise ContractError("dependency identity or manifest SHA mismatch")
            self._dependencies[package_id] = bundle
        return self._dependencies[package_id]

    def resolve_file(self, row):
        if "blob_pack" not in row:
            return contained(self.root, row["path"])
        dependency = self.dependency(row["blob_pack"])
        other = dependency.files.get(row["asset_id"])
        if other is None:
            raise ContractError("dependency asset_id is not declared")
        bound = ("path", "sha256", "bytes", "role", "rights_status", "allowed_uses",
                 "exposure", "held", "reference_scope")
        if any(other.get(key) != row.get(key) for key in bound):
            raise ContractError("dependency asset descriptor mismatch")
        return dependency.resolve_file(other)

    def check_file(self, row):
        result = {"asset_id": row["asset_id"], "path": row["path"], "status": "failed"}
        try:
            path = self.resolve_file(row)
            if not path.is_file():
                result["status"] = "missing"
            else:
                digest, size = file_digest(path)
                result.update(actual_bytes=size, actual_sha256=digest)
                result["status"] = "ok" if (size == row["bytes"] and digest == row["sha256"]) else "tampered"
        except (OSError, ValueError) as error:
            result.update(status="invalid", error=str(error))
        return result

    def _extras(self):
        expected = {r["path"] for r in self.files.values() if "blob_pack" not in r}
        expected.add("manifest.json")
        extra = []
        walk_errors = []

        def on_error(error):
            walk_errors.append(str(error))

        for directory, folders, names in os.walk(self.root, followlinks=False, onerror=on_error):
            base = Path(directory)
            for folder in list(folders):
                path = base / folder
                if path.is_symlink():
                    extra.append(path.relative_to(self.root).as_posix() + "/ [symlink]")
                    folders.remove(folder)
            for name in names:
                path = base / name
                relative = path.relative_to(self.root).as_posix()
                if relative not in expected:
                    extra.append(relative)
        return sorted(extra), walk_errors

    def verify(self, *, sealed_references=False):
        """Check inputs; a sealed preflight never opens reference-role payloads.

        Sealed reference hashes remain declarations, explicitly outside the
        returned integrity coverage. Ordinary verification retains its behavior.
        """
        rows = []
        for row in self.files.values():
            if sealed_references and row["role"] == "reference":
                rows.append({"asset_id": row["asset_id"], "path": row["path"],
                             "status": "sealed_reference_not_read"})
            else:
                rows.append(self.check_file(row))
        extras, walk_errors = self._extras()
        dependency_results = []
        for package_id in self.declarations:
            try:
                child = self.dependency(package_id).verify(sealed_references=sealed_references)
                dependency_results.append({"package_id": package_id, "report": child})
            except (OSError, ValueError) as error:
                dependency_results.append({"package_id": package_id, "error": str(error)})
        counts = dict(Counter(row["status"] for row in rows))
        ok = (all(row["status"] in {"ok", "sealed_reference_not_read"} for row in rows) and not extras and not walk_errors
              and all(d.get("report", {}).get("ok", False) for d in dependency_results))
        return {
            "schema_version": "paper-d-team-verification-v1", "package_id": self.package_id,
            "manifest_sha256": self.manifest_sha256, "ok": ok,
            "expected_files": len(rows), "record_count": len(self.manifest["records"]),
            "counts": counts, "files": rows, "extra_files": extras, "extra_count": len(extras),
            "walk_errors": walk_errors, "dependencies": dependency_results,
            "reference_integrity": "not_checked_sealed" if sealed_references else "included",
            "qualification": "file_integrity_only_not_musical_or_rights_certification",
        }

    def inventory(self):
        records = self.manifest["records"]
        return {
            "package_id": self.package_id, "version": self.manifest["version"],
            "manifest_sha256": self.manifest_sha256,
            "actual_file_entries": len(self.files), "actual_record_entries": len(records),
            "record_units": dict(Counter(row["unit"] for row in records)),
            "sections": dict(Counter(row["section"] for row in records)),
            "roles": dict(Counter(row["role"] for row in self.files.values())),
            "rights_status": dict(Counter(row["rights_status"] for row in self.files.values())),
            "record_exposure": dict(Counter(row["exposure"] for row in records)),
            "held_records": sum(row["held"] for row in records),
            "allowed_uses": self.manifest["allowed_uses"],
            "forbidden_uses": self.manifest["forbidden_uses"],
            "declared_counts": self.manifest.get("declared_counts", {}),
            "declared_counts_are": "source_declarations_not_verified_musical_work_counts",
            "dependencies": list(self.declarations),
        }

    def _record_policy_reasons(self, record):
        reasons = []
        if record.get("external_assets") is True:
            reasons.append("external_payload_not_in_package")
        if "smoke" not in record:
            reasons.append("no_development_loader_selection")
        if record.get("held") is not False:
            reasons.append("record_held")
        if record.get("exposure") not in {"development_exposed", "synthetic_development"}:
            reasons.append("exposure_not_development")
        if record.get("split", "").casefold() in RESERVED_SPLITS:
            reasons.append("reserved_or_test_split")
        if "development_smoke" not in record.get("allowed_uses", []):
            reasons.append("development_smoke_not_allowed")
        return reasons

    def record_diagnostic(self, record, file_status):
        """Return a stable, read-only readiness diagnosis for one record."""
        reasons = self._record_policy_reasons(record)
        assets = []
        for asset_id in record["asset_ids"]:
            descriptor = self.files[asset_id]
            status = file_status[asset_id]
            assets.append({
                "asset_id": asset_id, "role": descriptor["role"],
                "rights_status": descriptor["rights_status"],
                "exposure": descriptor["exposure"], "held": descriptor["held"],
                "file_status": status,
            })
            if status != "ok":
                reasons.append("asset_file_" + status)

        smoke = record.get("smoke")
        if smoke is not None:
            expected = (("input_asset_id", "input"),
                        ("development_label_asset_id", "development_label"))
            for field, role in expected:
                asset_id = smoke.get(field)
                if asset_id is None and field == "development_label_asset_id":
                    continue
                descriptor = self.files.get(asset_id)
                if descriptor is None:
                    reasons.append(field + "_missing_descriptor")
                    continue
                if descriptor["role"] != role:
                    reasons.append(field + "_wrong_role")
                if descriptor["rights_status"] != "cleared_for_team":
                    reasons.append(field + "_rights_not_cleared")
                if descriptor["held"] is not False:
                    reasons.append(field + "_held")
                if descriptor["exposure"] not in {"development_exposed", "synthetic_development"}:
                    reasons.append(field + "_exposure_not_development")
                if "development_smoke" not in descriptor["allowed_uses"]:
                    reasons.append(field + "_development_smoke_not_allowed")

        reasons = list(dict.fromkeys(reasons))
        if not reasons:
            status = "development_io_ready"
        elif record.get("external_assets") is True and "smoke" not in record:
            status = "external_metadata_only"
        elif any(reason.startswith("asset_file_") for reason in reasons):
            status = "blocked_file_integrity"
        else:
            status = "blocked_policy_or_scope"
        bridge = record.get("identity_bridge")
        return {
            "dataset": record["dataset"], "version": record["version"],
            "record_id": record["record_id"], "unit": record["unit"],
            "section": record["section"], "split": record["split"],
            "status": status, "reason_codes": reasons, "assets": assets,
            "external_payload_declared": record.get("external_assets") is True,
            "identity_bridge_status": "declared" if bridge is not None else "not_declared",
            "reference_scope": record["reference_scope"],
        }

    def diagnose(self, *, sealed_references=False):
        """Combine integrity and policy facts without loading private references."""
        verification = self.verify(sealed_references=sealed_references)
        file_status = {row["asset_id"]: row["status"] for row in verification["files"]}
        records = [self.record_diagnostic(row, file_status) for row in self.manifest["records"]]
        return {
            "schema_version": "paper-d-team-diagnostic-v1",
            "package_id": self.package_id, "version": self.manifest["version"],
            "manifest_sha256": self.manifest_sha256,
            "ok": verification["ok"],
            "record_count": len(records),
            "record_status_counts": dict(Counter(row["status"] for row in records)),
            "reason_counts": dict(Counter(reason for row in records for reason in row["reason_codes"])),
            "identity_bridge_counts": dict(Counter(row["identity_bridge_status"] for row in records)),
            "verification": {
                "ok": verification["ok"], "expected_files": verification["expected_files"],
                "counts": verification["counts"], "extra_count": verification["extra_count"],
                "walk_error_count": len(verification["walk_errors"]),
                "dependency_count": len(verification["dependencies"]),
                "dependencies_ok": all(d.get("report", {}).get("ok", False)
                                       for d in verification["dependencies"]),
            },
            "records": records,
            "qualification": "development_entry_diagnostic_not_musical_or_training_qualification",
        }

    def roots(self):
        result = {self.root}
        for package_id in self.declarations:
            result.update(self.dependency(package_id).roots())
        return result
