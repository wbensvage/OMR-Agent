"""Portable delivery boundary tests; runnable with Python -S and unittest."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from omr_agent.delivery.bundle import Bundle, file_digest
from omr_agent.delivery.contracts import ContractError
from omr_agent.delivery.dataset import PortableDataset, describe_payload
from omr_agent.delivery.results import ResultArchive, SmokeRun

ROOT = Path(__file__).resolve().parents[1]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf8")


def package(root, *, package_id="fixture"):
    root.mkdir()
    files = []
    for asset_id, name, role, text in (
        ("image", "input.abc", "input", "X:1\nM:3/4\nL:1/8\nK:D\nz2 z2 A2|\n"),
        ("label", "label.abc", "development_label", "X:1\nM:3/4\nL:1/8\nK:D\nz2 z2 A2|\n"),
    ):
        path = root / name
        path.write_text(text, encoding="utf8")
        digest, size = file_digest(path)
        files.append(dict(asset_id=asset_id, path=name, sha256=digest, bytes=size, role=role,
                          rights_status="cleared_for_team", allowed_uses=["inventory", "development_smoke"],
                          exposure="synthetic_development", held=False,
                          reference_scope="self_authored_development_not_gold"))
    record = dict(dataset="synthetic", version="v1", record_id="demo", unit="demo_case",
                  section="development", split="development", exposure="synthetic_development",
                  held=False, allowed_uses=["inventory", "development_smoke"],
                  reference_scope="self_authored_development_not_gold", page_context={},
                  asset_ids=["image", "label"],
                  smoke={"input_asset_id": "image", "development_label_asset_id": "label"})
    metadata = dict(record, record_id="metadata_only", allowed_uses=["inventory"], asset_ids=[])
    del metadata["smoke"]
    manifest = dict(schema_version="paper-d-team-bundle-v1", package_id=package_id, version="v1",
                    data_root=".", allowed_uses=["inventory", "development_smoke"],
                    forbidden_uses=["training", "formal_evaluation"], records=[record, metadata], files=files)
    write_json(root / "manifest.json", manifest)
    return manifest


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "fixture"
        self.manifest = package(self.root)

    def save(self):
        write_json(self.root / "manifest.json", self.manifest)

    def smoke(self):
        return SmokeRun(Bundle(self.root)).run(self.base / "run", run_id="test-run")

    def test_integrity_counts_and_real_getitem(self):
        bundle = Bundle(self.root)
        self.assertTrue(bundle.verify()["ok"])
        item = PortableDataset(bundle)[0]
        self.assertIn(b"z2 z2 A2", item["input_bytes"])
        self.assertIn("z2 z2 A2", item["development_label_text"])
        self.assertEqual(item["input_summary"]["kind"], "utf8_text")
        self.assertEqual(bundle.inventory()["actual_record_entries"], 2)

    def test_missing_tampered_extra_keep_full_file_denominator(self):
        (self.root / "input.abc").unlink()
        (self.root / "label.abc").write_text("changed", encoding="utf8")
        (self.root / "unlisted.txt").write_text("extra", encoding="utf8")
        report = Bundle(self.root).verify()
        self.assertFalse(report["ok"])
        self.assertEqual(report["expected_files"], 2)
        self.assertEqual(report["counts"], {"missing": 1, "tampered": 1})
        self.assertEqual(report["extra_count"], 1)

    def test_missing_asset_writes_complete_blocked_run(self):
        (self.root / "input.abc").unlink()
        run = self.smoke()
        self.assertFalse(run["ok"])
        self.assertEqual(run["record_count"], 2)
        self.assertEqual(run["terminal_counts"], {"blocked_verification": 1, "not_selected": 1})

    def test_unsafe_or_null_asset_paths_are_refused(self):
        for value in (None, "", "../escape", "/absolute", "C:/absolute", "x\\y",
                      "x/../y", "x//y", "x/./y", "nul\x00path"):
            with self.subTest(path=value):
                self.manifest["files"][0]["path"] = value
                self.save()
                with self.assertRaises(ContractError):
                    Bundle(self.root)

    def test_duplicate_ids_and_boolean_sizes_are_refused(self):
        self.manifest["files"][1]["asset_id"] = "image"
        self.save()
        with self.assertRaises(ContractError):
            Bundle(self.root)
        self.manifest["files"][1]["asset_id"] = "label"
        self.manifest["files"][0]["bytes"] = True
        self.save()
        with self.assertRaises(ContractError):
            Bundle(self.root)

    def test_duplicate_json_keys_are_refused(self):
        (self.root / "manifest.json").write_text('{"schema_version":"x","schema_version":"y"}')
        with self.assertRaises(ContractError):
            Bundle(self.root)

    def test_policy_rejections_leave_one_terminal_per_record(self):
        for changes in (
            {"held": True}, {"split": "heldout"}, {"exposure": "unknown"}, {"allowed_uses": ["inventory"]},
        ):
            with self.subTest(changes=changes):
                record = dict(self.manifest["records"][0], **changes)
                self.manifest["records"][0] = record
                self.save()
                item = PortableDataset(Bundle(self.root))
                with self.assertRaises(ContractError):
                    item[0]
                self.manifest["records"][0].update(
                    held=False, split="development", exposure="synthetic_development",
                    allowed_uses=["inventory", "development_smoke"],
                )

    def test_reference_role_never_becomes_a_smoke_input(self):
        self.manifest["files"][0]["role"] = "reference"
        self.save()
        run = self.smoke()
        self.assertEqual(run["queue_count"], 0)
        self.assertEqual(run["terminal_counts"]["failed_development"], 1)
        self.assertEqual(run["record_count"], 2)

    def test_training_policy_cannot_be_added_to_v1(self):
        self.manifest["allowed_uses"].append("training")
        self.save()
        with self.assertRaises(ContractError):
            Bundle(self.root)

    def test_output_cannot_mutate_input_package_or_overwrite(self):
        with self.assertRaises(ContractError):
            SmokeRun(Bundle(self.root)).run(self.root / "new_run")
        self.smoke()
        with self.assertRaises(ContractError):
            self.smoke()

    def test_successful_run_queue_excludes_labels_and_has_full_ledger(self):
        run = self.smoke()
        self.assertTrue(run["ok"])
        self.assertEqual(run["terminal_counts"], {"loaded_development": 1, "not_selected": 1})
        queue = json.loads((self.base / "run/queue.jsonl").read_text())
        self.assertNotIn("development_label", queue)
        self.assertNotIn("z2 z2 A2", (self.base / "run/queue.jsonl").read_text())
        self.assertFalse(queue["training_eligible"])

    def test_result_archive_contains_only_declared_outputs(self):
        self.smoke()
        result = ResultArchive(self.base / "run").pack(self.base / "results.zip")
        self.assertTrue(result["ok"])
        with zipfile.ZipFile(self.base / "results.zip") as archive:
            self.assertIn("run.json", archive.namelist())
            self.assertNotIn("input.abc", archive.namelist())
            self.assertNotIn("label.abc", archive.namelist())
        with self.assertRaises(ContractError):
            ResultArchive(self.base / "run").pack(self.base / "results.zip")

    def test_result_undeclared_secrets_are_refused(self):
        self.smoke()
        (self.base / "run/.env").write_text("SECRET=example")
        with self.assertRaises(ContractError):
            ResultArchive(self.base / "run").pack(self.base / "results.zip")
        self.assertFalse((self.base / "results.zip").exists())

    def test_result_escape_and_raw_input_duplicate_are_refused(self):
        self.smoke()
        path = self.base / "run/run.json"
        run = json.loads(path.read_text())
        run["artifacts"][0]["path"] = "../input.abc"
        write_json(path, run)
        with self.assertRaises(ContractError):
            ResultArchive(self.base / "run").pack(self.base / "results.zip")

    def test_raw_input_sha_cannot_be_repacked_as_a_new_artifact(self):
        self.smoke()
        directory = self.base / "run"
        copied = directory / "derived_copy.abc"
        copied.write_bytes((self.root / "input.abc").read_bytes())
        digest, size = file_digest(copied)
        run = json.loads((directory / "run.json").read_text())
        run["artifacts"].append({"path": copied.name, "role": "derived", "sha256": digest, "bytes": size})
        write_json(directory / "run.json", run)
        with self.assertRaises(ContractError):
            ResultArchive(directory).pack(self.base / "results.zip")

    def test_credential_content_is_refused(self):
        self.smoke()
        self.rewrite_receipt("run.log", "ghp_" + "a" * 36)
        with self.assertRaisesRegex(ContractError, "credential"):
            ResultArchive(self.base / "run").pack(self.base / "results.zip")

    def test_result_queue_denominator_is_validated(self):
        self.smoke()
        path = self.base / "run/run.json"
        run = json.loads(path.read_text())
        run["queue_count"] = 2
        write_json(path, run)
        with self.assertRaisesRegex(ContractError, "denominator"):
            ResultArchive(self.base / "run").pack(self.base / "results.zip")

    def test_dependency_manifest_and_asset_binding_are_verified(self):
        common = self.base / "common"
        common_manifest = package(common, package_id="common")
        digest = hashlib.sha256((common / "manifest.json").read_bytes()).hexdigest()
        self.manifest["dependencies"] = [{"package_id": "common", "manifest_sha256": digest}]
        for row in self.manifest["files"]:
            (self.root / row["path"]).unlink()
            row["blob_pack"] = "common"
        self.save()
        bundle = Bundle(self.root)
        self.assertTrue(bundle.verify()["ok"])
        self.assertTrue(PortableDataset(bundle)[0]["input_bytes"])
        common_manifest["version"] = "modified"
        write_json(common / "manifest.json", common_manifest)
        self.assertFalse(Bundle(self.root).verify()["ok"])

    def test_dependency_metadata_cannot_expand_permission(self):
        common = self.base / "common"
        package(common, package_id="common")
        digest = hashlib.sha256((common / "manifest.json").read_bytes()).hexdigest()
        self.manifest["dependencies"] = [{"package_id": "common", "manifest_sha256": digest}]
        row = self.manifest["files"][0]
        (self.root / row["path"]).unlink()
        row["blob_pack"] = "common"
        row["reference_scope"] = "different authority"
        self.save()
        self.assertFalse(Bundle(self.root).verify()["ok"])

    def test_missing_dependency_retains_primary_file_denominator(self):
        self.manifest["dependencies"] = [{"package_id": "missing", "manifest_sha256": "0" * 64}]
        self.manifest["files"][0]["blob_pack"] = "missing"
        self.save()
        report = Bundle(self.root).verify()
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["files"]), 2)
        self.assertEqual(report["files"][0]["status"], "invalid")

    def test_image_and_pdf_headers_are_explicitly_not_full_validation(self):
        png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 4, 6) + b"\x08\x02\0\0\0" + b"0000"
        description = describe_payload(png, "image.png")
        self.assertEqual((description["width"], description["height"]), (4, 6))
        self.assertEqual(description["validation"], "header_only")
        self.assertEqual(describe_payload(b"%PDF-1.4\nfixture", "page.pdf")["kind"], "pdf")
        with self.assertRaises(ContractError):
            describe_payload(b"\x89PNG\r\n\x1a\n", "image.png")

    def test_content_addressed_asset_namespace_is_supported_and_bound(self):
        row = self.manifest["files"][0]
        new_id = "sha256:" + row["sha256"]
        row["asset_id"] = new_id
        record = self.manifest["records"][0]
        record["asset_ids"][0] = new_id
        record["smoke"]["input_asset_id"] = new_id
        self.save()
        self.assertTrue(Bundle(self.root).verify()["ok"])
        self.assertTrue(PortableDataset(Bundle(self.root))[0]["input_bytes"])
        row["asset_id"] = "sha256:" + "0" * 64
        self.save()
        with self.assertRaises(ContractError):
            Bundle(self.root)

    def test_selected_denominator_cannot_disagree_with_terminals(self):
        self.smoke()
        path = self.base / "run/run.json"
        run = json.loads(path.read_text())
        run["selected_count"] = 0
        write_json(path, run)
        with self.assertRaisesRegex(ContractError, "denominator"):
            ResultArchive(self.base / "run")

    def rewrite_receipt(self, name, value):
        directory = self.base / "run"
        path = directory / name
        path.write_text(value, encoding="utf8")
        run = json.loads((directory / "run.json").read_text())
        digest, size = file_digest(path)
        row = next(r for r in run["artifacts"] if r["path"] == name)
        row.update(sha256=digest, bytes=size)
        write_json(directory / "run.json", run)

    def test_queue_input_cannot_wrap_private_label_text(self):
        self.smoke()
        item = json.loads((self.base / "run/queue.jsonl").read_text())
        item["input"]["text"] = (self.root / "label.abc").read_text()
        self.rewrite_receipt("queue.jsonl", json.dumps(item) + "\n")
        with self.assertRaisesRegex(ContractError, "queue input"):
            ResultArchive(self.base / "run").pack(self.base / "results.zip")

    def test_transformed_label_is_not_a_supported_derived_receipt(self):
        self.smoke()
        directory = self.base / "run"
        copied = directory / "derived.abc"
        copied.write_text((self.root / "label.abc").read_text() + "\n")
        digest, size = file_digest(copied)
        run = json.loads((directory / "run.json").read_text())
        run["artifacts"].append({"path": copied.name, "role": "derived", "sha256": digest, "bytes": size})
        write_json(directory / "run.json", run)
        with self.assertRaisesRegex(ContractError, "five fixed"):
            ResultArchive(directory).pack(self.base / "results.zip")

    def test_cli_runs_without_site_packages(self):
        command = [sys.executable, "-S", str(ROOT / "scripts/paper_d_team.py")]
        for args in (["verify", str(self.root)], ["list", str(self.root)]):
            result = subprocess.run(command + args, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
