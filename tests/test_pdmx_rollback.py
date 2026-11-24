"""Rollback engineering checks with explicit synthetic snapshot provenance."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from omr_agent.data import pdmx_rollback as rollback
from omr_agent.data import pdmx_processor as processor
from unittest.mock import patch


class RollbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = self.root / "run"
        self.run.mkdir()
        self.stages = {"C0": "X:1\r\nK:C\r\n(C)- C|\r\n",
                       "C1": "X:1\nK:C\n(C)- C|\n",
                       "C2": "X:1\nK:C\n(C-) C|\n"}
        self.receipt = {"result_schema": "pdmx-development-result-v1",
                        "stage_artifacts": rollback.stage_artifacts(self.stages)}
        for name, text in self.stages.items():
            (self.run / (name + ".abc")).write_bytes(text.encode("utf-8"))
        self.pin = self.save_receipt()

    def save_receipt(self):
        raw = json.dumps(self.receipt).encode("utf-8")
        (self.run / "result.json").write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def restore(self, **kwargs):
        return rollback.restore_run(self.run, self.root / "restored.abc",
                                    expected_result_sha256=self.pin, **kwargs)

    def test_restores_exact_text_before_rules_and_before_preprocessing(self):
        for target in ("C0", "C1"):
            with self.subTest(target=target):
                output = self.root / (target + ".restored")
                result = rollback.restore_run(self.run, output,
                    expected_result_sha256=self.pin, target=target)
                self.assertEqual(output.read_bytes(), self.stages[target].encode("utf-8"))
                self.assertTrue(result["all_archived_stages_verified"])
        self.assertEqual((self.run / "C2.abc").read_bytes(), self.stages["C2"].encode("utf-8"))

    def test_every_snapshot_is_verified_even_if_not_restored(self):
        for stage in ("C0", "C1", "C2"):
            with self.subTest(stage=stage):
                path = self.run / (stage + ".abc")
                original = path.read_bytes()
                path.write_bytes(original + b"% changed")
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    self.restore()
                self.assertFalse((self.root / "restored.abc").exists())
                path.write_bytes(original)

    def test_modified_receipt_rejected_against_original_pin(self):
        self.receipt["stage_artifacts"]["stages"]["C1"]["sha256"] = "0" * 64
        self.save_receipt()
        with self.assertRaisesRegex(ValueError, "receipt SHA256 mismatch"):
            self.restore()

    def test_duplicate_json_keys_rejected_even_with_matching_pin(self):
        raw = b'{"result_schema":"pdmx-development-result-v1","result_schema":"other"}'
        (self.run / "result.json").write_bytes(raw)
        self.pin = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.restore()

    def test_missing_and_malformed_receipts_fail_before_output(self):
        valid = copy.deepcopy(self.receipt)
        mutations = [None, {}, {"schema": rollback.SCHEMA, "encoding": "utf-8", "stages": {}},
                     copy.deepcopy(valid["stage_artifacts"])]
        mutations[-1]["stages"]["C0"]["bytes"] = True
        for manifest in mutations:
            with self.subTest(manifest=manifest):
                self.receipt = dict(valid, stage_artifacts=manifest)
                self.pin = self.save_receipt()
                with self.assertRaises(ValueError):
                    self.restore()
                self.assertFalse((self.root / "restored.abc").exists())

    def test_existing_output_is_never_overwritten(self):
        output = self.root / "restored.abc"
        output.write_bytes(b"KEEP")
        with self.assertRaises(FileExistsError):
            self.restore()
        self.assertEqual(output.read_bytes(), b"KEEP")

    def test_invalid_target_and_pin_rejected(self):
        for pin in ("", "0" * 63, "G" * 64, None):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                rollback.prepare_restore(self.run, expected_result_sha256=pin)
        with self.assertRaises(ValueError):
            self.restore(target="C2")

    def test_process_supplies_actual_snapshots_without_claiming_external_checks(self):
        from test_pdmx_faithful_profile import fake_readers
        text = self.stages["C1"]
        with patch.object(processor, "inspect", side_effect=fake_readers):
            result = processor.process(text, "instrument_unconfirmed",
                                       profile=processor.FAITHFUL_PROFILE)
        self.assertNotEqual(result["C1"], result["C2"])
        self.assertEqual(result["stage_artifacts"],
                         rollback.stage_artifacts({k: result[k] for k in ("C0", "C1", "C2")}))
        self.assertEqual(result["external_checks"]["original_pdf_visual"]["status"], "not_executed")
