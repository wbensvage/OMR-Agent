"""Research entry boundaries: self-authored payloads and metadata only."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from omr_agent.data.pdmx_research_access import ResearchDataset, CONTRACT_SCHEMA, EXPOSURE_SCHEMA
from omr_agent.delivery.bundle import Bundle
from omr_agent.delivery.contracts import ContractError
from test_team_delivery import package


def dump(path, value):
    raw = json.dumps(value).encode("utf8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class ResearchAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / "fixture"
        self.manifest = package(self.package)
        self.exposure = {"schema": EXPOSURE_SCHEMA, "domain": "synthetic finite domain",
            "rows": [{"source_ID": "external-one", "reasons": ["A36"]}],
            "unresolved_new_external_exposure_groups": [{"source_ID": "external-one", "reasons": ["A36"]}],
            "global_propagation_complete": False}
        self.exposure_path = self.root / "exposure.json"
        self.contract_path = self.root / "access.json"
        self.repin()

    def repin(self):
        manifest_sha = dump(self.package / "manifest.json", self.manifest)
        exposure_sha = dump(self.exposure_path, self.exposure)
        self.contract = {"schema": CONTRACT_SCHEMA, "package_id": "fixture", "package_version": "v1",
            "manifest_sha256": manifest_sha, "allowed_uses": ["development_smoke"],
            "association_domain": self.exposure["domain"],
            "exposure_receipt": {"path": "exposure.json", "sha256": exposure_sha}}
        self.pin = dump(self.contract_path, self.contract)

    def access(self, *, purpose="development_smoke", pin=None):
        return ResearchDataset(Bundle(self.package), self.contract_path,
            expected_contract_sha256=self.pin if pin is None else pin, purpose=purpose)

    def read(self, access):
        return access.load(dataset="synthetic", version="v1", record_id="demo")

    def guard_payload(self):
        original = Path.open
        def guarded(path, *args, **kwargs):
            if Path(path).name in {"input.abc", "label.abc"}:
                raise AssertionError("Payload opened before rejection")
            return original(path, *args, **kwargs)
        return patch.object(Path, "open", guarded)

    def test_actual_load_and_complete_metadata_audit(self):
        access = self.access()
        item = self.read(access)
        self.assertIn(b"z2 z2 A2", item["input_bytes"])
        self.assertIn("z2 z2 A2", item["development_label_text"])
        with self.guard_payload():
            report = access.audit()
        self.assertEqual(report["record_count"], 2)
        self.assertEqual([r["status"] for r in report["records"]], ["DEVELOPMENT_CANDIDATE", "NOT_SELECTED"])
        self.assertEqual(report["unresolved_external_ids"], ["external-one"])
        for field in ("global_propagation_complete", "no_hit_is_clean",
                      "independent_evaluation_qualified", "training_qualified"):
            self.assertIs(report[field], False)

    def test_wrong_contract_pin_rejects_before_payload(self):
        with self.guard_payload(), self.assertRaises(ContractError):
            self.access(pin="0" * 64)

    def test_wrong_package_identity_version_and_manifest_pin_reject(self):
        original = copy.deepcopy(self.contract)
        for key, value in (("package_id", "other"), ("package_version", "v2"), ("manifest_sha256", "0" * 64)):
            with self.subTest(key=key):
                self.contract = dict(original, **{key: value})
                self.pin = dump(self.contract_path, self.contract)
                with self.guard_payload(), self.assertRaises(ContractError):
                    self.access()

    def test_forbidden_uses_cannot_be_granted_by_contract(self):
        for purpose in ("formal_evaluation", "independent_evaluation", "training", "unknown"):
            with self.subTest(purpose=purpose):
                self.contract["allowed_uses"] = [purpose]
                self.pin = dump(self.contract_path, self.contract)
                with self.guard_payload(), self.assertRaises(ContractError):
                    self.access(purpose=purpose)

    def test_record_hold_reserved_and_unknown_exposure_reject_before_payload(self):
        for key, value in (("held", True), ("split", "test"), ("exposure", "unknown"),
                           ("allowed_uses", ["inventory"])):
            with self.subTest(key=key):
                saved = copy.deepcopy(self.manifest)
                self.manifest["records"][0][key] = value
                self.repin()
                with self.guard_payload(), self.assertRaises(ContractError):
                    self.read(self.access())
                self.manifest = saved

    def test_asset_rights_hold_exposure_and_role_reject_before_payload(self):
        for key, value in (("held", True), ("rights_status", "unknown"),
                           ("exposure", "unknown"), ("role", "reference_only")):
            with self.subTest(key=key):
                saved = copy.deepcopy(self.manifest)
                self.manifest["files"][0][key] = value
                self.repin()
                with self.guard_payload(), self.assertRaises(ContractError):
                    self.read(self.access())
                self.manifest = saved

    def test_metadata_only_record_cannot_be_loaded(self):
        with self.guard_payload(), self.assertRaises(ContractError):
            self.access().load(dataset="synthetic", version="v1", record_id="metadata_only")

    def test_record_requires_full_namespace(self):
        with self.guard_payload(), self.assertRaises(ContractError):
            self.access().load(dataset="other", version="v1", record_id="demo")

    def test_post_binding_manifest_and_asset_descriptor_mutation_reject(self):
        access = self.access()
        access.bundle.manifest["records"][0]["held"] = True
        with self.guard_payload(), self.assertRaises(ContractError):
            self.read(access)
        access = self.access()
        access.bundle.files["image"] = dict(access.bundle.files["image"], rights_status="unknown")
        with self.guard_payload(), self.assertRaises(ContractError):
            self.read(access)

    def test_changed_disk_manifest_reject_before_payload(self):
        access = self.access()
        self.manifest["records"][0]["held"] = True
        dump(self.package / "manifest.json", self.manifest)
        with self.guard_payload(), self.assertRaises(ContractError):
            self.read(access)

    def test_exposure_version_domain_and_coverage_cannot_disappear(self):
        saved = copy.deepcopy(self.exposure)
        for mutation in ("rows", "domain", "global"):
            self.exposure = copy.deepcopy(saved)
            if mutation == "rows":
                self.exposure["rows"] = []
            elif mutation == "domain":
                self.exposure["domain"] = None
            else:
                del self.exposure["global_propagation_complete"]
            self.repin()
            with self.guard_payload(), self.assertRaises(ContractError):
                self.access()

    def test_changed_exposure_and_duplicate_keys_reject(self):
        self.exposure_path.write_text("{}", encoding="utf8")
        with self.guard_payload(), self.assertRaises(ContractError):
            self.access()
        raw = b'{"schema":"one","schema":"two"}'
        self.contract_path.write_bytes(raw)
        self.pin = hashlib.sha256(raw).hexdigest()
        with self.guard_payload(), self.assertRaises(ContractError):
            self.access()
