"""Pinned development access; finite exposure metadata never grants heldout status."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from omr_agent.delivery.bundle import Bundle
from omr_agent.delivery.contracts import ContractError
from omr_agent.delivery.dataset import PortableDataset, permit

CONTRACT_SCHEMA = "pdmx-research-access-v1"
EXPOSURE_SCHEMA = "machine-field-certificate-v1-exclusion-sidecar"


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("Duplicate research metadata key: " + key)
        result[key] = value
    return result


def _sha(value):
    if (not isinstance(value, str) or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ContractError("Expected lowercase SHA256")
    return value


def pinned_json(path, expected_sha256):
    _sha(expected_sha256)
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ContractError("Expected regular pinned metadata file")
    with path.open("rb") as stream:
        raw = stream.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ContractError("Research metadata version/hash mismatch")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs)


class ResearchDataset:
    """An explicit new access path; legacy loaders keep their old scope.

    This release loads only already-exposed development items. It consumes a
    pinned finite association receipt, including its unresolved external IDs;
    it provides no independent-evaluation or training grant.
    """
    def __init__(self, bundle, contract_path, *, expected_contract_sha256, purpose):
        self.bundle = bundle
        self.purpose = purpose
        contract_path = Path(contract_path)
        self.contract = pinned_json(contract_path, expected_contract_sha256)
        required = {"schema", "package_id", "package_version", "manifest_sha256",
                    "allowed_uses", "association_domain", "exposure_receipt"}
        if not isinstance(self.contract, dict) or set(self.contract) != required:
            raise ContractError("Unknown or missing research contract fields")
        if self.contract["schema"] != CONTRACT_SCHEMA:
            raise ContractError("Unsupported research contract")
        binding = self.contract["exposure_receipt"]
        if (not isinstance(binding, dict) or set(binding) != {"path", "sha256"}
                or not isinstance(binding["path"], str) or not binding["path"]):
            raise ContractError("Pinned exposure receipt required")
        exposure_path = Path(binding["path"])
        if not exposure_path.is_absolute():
            exposure_path = contract_path.parent / exposure_path
        self.exposure = pinned_json(exposure_path, binding["sha256"])
        if not isinstance(self.exposure, dict) or self.exposure.get("schema") != EXPOSURE_SCHEMA:
            raise ContractError("Unsupported finite association receipt")
        if self.contract["association_domain"] != self.exposure.get("domain"):
            raise ContractError("Association domain differs from frozen receipt")
        rows = self.exposure.get("rows")
        unresolved = self.exposure.get("unresolved_new_external_exposure_groups")
        if (not isinstance(rows, list) or not isinstance(unresolved, list)
                or type(self.exposure.get("global_propagation_complete")) is not bool):
            raise ContractError("Missing association coverage or unresolved ledger")
        for entries in (rows, unresolved):
            ids = []
            for row in entries:
                if (not isinstance(row, dict) or not isinstance(row.get("source_ID"), str)
                        or not row["source_ID"].strip()
                        or not isinstance(row.get("reasons"), list) or not row["reasons"]):
                    raise ContractError("Malformed association/exposure row")
                ids.append(row["source_ID"])
            if len(ids) != len(set(ids)):
                raise ContractError("Duplicate association/exposure identity")
        if any(row.get("source_ID") not in {r["source_ID"] for r in rows} for row in unresolved):
            raise ContractError("Unresolved exposure missing from complete row ledger")
        self.unresolved_ids = tuple(row["source_ID"] for row in unresolved)
        if not isinstance(self.contract["association_domain"], str) or not self.contract["association_domain"].strip():
            raise ContractError("Explicit finite association domain required")
        self._manifest = json.loads(bundle.manifest_bytes.decode("utf-8-sig"), object_pairs_hook=_pairs)
        self._check_binding()
        uses = self.contract["allowed_uses"]
        if (not isinstance(uses, list) or not uses
                or any(not isinstance(use, str) for use in uses)
                or len(uses) != len(set(uses))):
            raise ContractError("Invalid research use list")
        # Grant is deliberately narrower than a user-supplied contract declaration.
        if purpose != "development_smoke" or purpose not in uses:
            raise ContractError("This access path grants development_smoke only; unresolved external associations="
                                + str(len(self.unresolved_ids)))
        if purpose not in self._manifest["allowed_uses"] or purpose in self._manifest["forbidden_uses"]:
            raise ContractError("Package does not permit requested research use")
        self.dataset = PortableDataset(bundle)

    def _check_binding(self):
        current = pinned_json(self.bundle.root / "manifest.json", self.contract["manifest_sha256"])
        expected_files = {r["asset_id"]: r for r in self._manifest["files"]}
        if current != self._manifest or self.bundle.files != expected_files:
            raise ContractError("Manifest or asset descriptor changed after binding")
        if (self.bundle.manifest != self._manifest
                or self.bundle.manifest_sha256 != _sha(self.contract["manifest_sha256"])
                or self.bundle.package_id != self.contract["package_id"]
                or self._manifest["version"] != self.contract["package_version"]):
            raise ContractError("Package version or parsed manifest binding differs")
        if hashlib.sha256(self.bundle.manifest_bytes).hexdigest() != self.contract["manifest_sha256"]:
            raise ContractError("Package manifest byte binding differs")

    def audit(self):
        self._check_binding()
        rows = []
        for record in self._manifest["records"]:
            row = {"dataset": record["dataset"], "version": record["version"],
                   "record_id": record["record_id"], "status": "NOT_SELECTED"}
            if "smoke" in record:
                try:
                    permit(record)
                    row["status"] = "DEVELOPMENT_CANDIDATE"
                except (ValueError, TypeError) as error:
                    row.update(status="REJECTED", reason=str(error))
            rows.append(row)
        return {"schema": "pdmx-research-access-audit-v1",
                "package_id": self.bundle.package_id, "purpose": self.purpose,
                "association_domain": self.contract["association_domain"],
                "unresolved_external_ids": list(self.unresolved_ids),
                "global_propagation_complete": self.exposure["global_propagation_complete"],
                "records": rows, "record_count": len(rows),
                "no_hit_is_clean": False, "independent_evaluation_qualified": False,
                "training_qualified": False, "content_reads": 0}

    def load(self, *, dataset, version, record_id):
        self._check_binding()
        wanted = (dataset, version, record_id)
        matches = [i for i, row in enumerate(self.dataset.records)
                   if (row["dataset"], row["version"], row["record_id"]) == wanted]
        if len(matches) != 1:
            raise ContractError("Exact namespaced development record not uniquely selectable")
        # Revalidate the record before PortableDataset can open any payload.
        record = self.dataset.records[matches[0]]
        frozen = [r for r in self._manifest["records"]
                  if (r["dataset"], r["version"], r["record_id"]) == wanted]
        if len(frozen) != 1 or record != frozen[0]:
            raise ContractError("Loaded record differs from pinned manifest")
        permit(record)
        return self.dataset[matches[0]]


def main(argv=None):
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--expected-contract-sha256", required=True)
    parser.add_argument("--purpose", required=True)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--record", nargs=3, metavar=("DATASET", "VERSION", "ID"))
    args = parser.parse_args(argv)
    access = ResearchDataset(Bundle(args.package, data_root=args.data_root), args.contract,
        expected_contract_sha256=args.expected_contract_sha256, purpose=args.purpose)
    if args.record:
        item = access.load(dataset=args.record[0], version=args.record[1], record_id=args.record[2])
        report = {"status": "DEVELOPMENT_LOADED", "input": item["input_descriptor"],
                  "input_summary": item["input_summary"],
                  "label_summary": item.get("development_label_summary"),
                  "independent_evaluation_qualified": False}
    else:
        report = access.audit()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
