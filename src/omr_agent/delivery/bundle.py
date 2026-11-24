"""Read-only package inventory with complete file-status accounting."""
from __future__ import annotations

from collections import Counter
import hashlib
import os
from pathlib import Path

from .contracts import ContractError, contained, read_json, validate_manifest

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

    def verify(self):
        rows = [self.check_file(row) for row in self.files.values()]
        extras, walk_errors = self._extras()
        dependency_results = []
        for package_id in self.declarations:
            try:
                child = self.dependency(package_id).verify()
                dependency_results.append({"package_id": package_id, "report": child})
            except (OSError, ValueError) as error:
                dependency_results.append({"package_id": package_id, "error": str(error)})
        counts = dict(Counter(row["status"] for row in rows))
        ok = (all(row["status"] == "ok" for row in rows) and not extras and not walk_errors
              and all(d.get("report", {}).get("ok", False) for d in dependency_results))
        return {
            "schema_version": "paper-d-team-verification-v1", "package_id": self.package_id,
            "manifest_sha256": self.manifest_sha256, "ok": ok,
            "expected_files": len(rows), "record_count": len(self.manifest["records"]),
            "counts": counts, "files": rows, "extra_files": extras, "extra_count": len(extras),
            "walk_errors": walk_errors, "dependencies": dependency_results,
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

    def roots(self):
        result = {self.root}
        for package_id in self.declarations:
            result.update(self.dependency(package_id).roots())
        return result
