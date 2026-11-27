"""Synthetic receipt controls; no music processor or converter execution."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from omr_agent.data import pdmx_knowledge_execution as binding
from omr_agent.data import pdmx_processor as processor
from omr_agent.data.pdmx_field_compare import FIELDS
from omr_agent.data.pdmx_rollback import stage_artifacts

ROOT = Path(__file__).resolve().parents[1]


class ExecutionBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.run = self.folder / "archive"
        self.run.mkdir()
        self.stages = dict(C0="X:1\nK:C\nC1/ D1/|\n",
                           C1="X:1\nK:C\nC1/2 D1/2|\n",
                           C2="X:1\nK:C\nC1/2 D1/2|\n")
        for stage, text in self.stages.items():
            (self.run / (stage + ".abc")).write_bytes(text.encode("utf8"))
        task = processor.prepare_task_context("instrument_unconfirmed",
                    profile=processor.FAITHFUL_PROFILE, enable_spelling=True)
        snapshot = dict(ok=True, signature=["synthetic_receipt_fixture"],
                        field_signatures={k: dict(count=0, sha256="0"*64) for k in FIELDS})
        readers = {r: copy.deepcopy(snapshot) for r in ("v238", "v245")}
        self.receipt = dict(
            result_schema="pdmx-development-result-v1", task=task,
            task_sha256=processor.task_fingerprint(task), flags=dict(task["flags"]),
            gate_fields=list(FIELDS), external_checks=task["external_checks"],
            task_claim=dict(claim=processor.TASK_CLAIM, status="established", gate_stage="C1_to_C2"),
            base_profile=processor.FAITHFUL_PROFILE, profile=processor.FAITHFUL_PROFILE+"-F01-optin",
            source_group="instrument_unconfirmed", baseline_readers=copy.deepcopy(readers),
            final_readers=copy.deepcopy(readers), reader_preserved=True,
            rules=[dict(rule=r, status="unchanged") for r in processor.FAITHFUL_COMPATIBILITY],
            spelling=dict(enabled=True, status="reader_checked_development", edits=[{"fixture": True}],
                          readers={r: dict(before_ok=True, after_ok=True,
                              fields=dict(all_compared_fields_equal=True,
                                          fields={k: dict(equal=True, removed=0, added=0) for k in FIELDS}))
                                   for r in ("v238", "v245")}),
            decoration_spelling=dict(enabled=False), letter_spelling=dict(enabled=False),
            c1_changed=True, c2_changed=False, stage_artifacts=stage_artifacts(self.stages),
            training_eligible=False, evaluation_eligible=False)
        path = "src/omr_agent/data/pdmx_processor.py"
        self.freeze = dict(schema=binding.FREEZE_SCHEMA, source_data_calls=0,
                           cases=[dict(id="fixture", rule="F01", abc=self.stages["C0"],
                                       expected=self.stages["C1"])],
                           implementation={path: dict(sha256=sha256((ROOT/path).read_bytes()).hexdigest())})
        self.ledger = dict(state="COMPLETE", cases=[
            dict(id="fixture", status="COMPLETE", c1_changed=True, changed=False)])
        self.save()

    def write(self, path, value):
        blob = json.dumps(value, sort_keys=True).encode("utf8")
        path.write_bytes(blob)
        return sha256(blob).hexdigest()

    def save(self):
        result_sha = self.write(self.run / "result.json", self.receipt)
        freeze_sha = self.write(self.folder / "freeze.json", self.freeze)
        self.ledger["freeze_sha256"] = freeze_sha
        self.ledger["cases"][0]["result_sha256"] = result_sha
        ledger_sha = self.write(self.folder / "ledger.json", self.ledger)
        self.options = dict(freeze_path=self.folder/"freeze.json", expected_freeze_sha256=freeze_sha,
                            ledger_path=self.folder/"ledger.json", expected_ledger_sha256=ledger_sha,
                            case_id="fixture", root=ROOT)

    def bind(self, **overrides):
        return binding.bind_archived_f01(self.run, **(self.options | overrides))

    def test_actual_reused_validators_bind_without_new_music_execution(self):
        with patch.object(processor, "abc2xml", side_effect=AssertionError("No reader calls")):
            result = self.bind()
        self.assertEqual(result["stage_changes"], {"C0_to_C1": True, "C1_to_C2": False})
        self.assertEqual([r["rule"] for r in result["pipeline"]], ["F01", "S21", "S22", "S24"])
        self.assertEqual(result["native_model_output"]["status"], "NOT_PROVIDED")
        self.assertFalse(result["E3_complete"])
        self.assertNotIn("C1/2", json.dumps(result))
        self.assertTrue(result["archived_text_verified"])

    def test_wrong_pins_and_formal_purpose_refused_before_stage_read(self):
        with patch.object(binding, "prepare_restore", side_effect=AssertionError("Must refuse first")):
            for name in ("expected_freeze_sha256", "expected_ledger_sha256"):
                with self.subTest(pin=name), self.assertRaises(ValueError):
                    self.bind(**{name: "0"*64})
            with self.assertRaises(ValueError):
                self.bind(purpose="evaluation")

    def test_duplicate_or_incomplete_case_and_freeze_binding_refused(self):
        for mutation in ("duplicate", "incomplete", "freeze"):
            with self.subTest(mutation=mutation):
                original = copy.deepcopy(self.ledger)
                if mutation == "duplicate":
                    self.ledger["cases"].append(copy.deepcopy(self.ledger["cases"][0]))
                elif mutation == "incomplete":
                    self.ledger["cases"][0]["status"] = "not_started"
                else:
                    self.ledger["state"] = "RUNNING"
                self.save()
                with self.assertRaises(ValueError):
                    self.bind()
                self.ledger = original
        self.save()
        self.ledger["freeze_sha256"] = "0"*64
        self.options["expected_ledger_sha256"] = self.write(self.folder/"ledger.json", self.ledger)
        with self.assertRaises(ValueError):
            self.bind()

    def test_result_and_any_stage_tampering_refused(self):
        original = (self.run/"result.json").read_bytes()
        (self.run/"result.json").write_bytes(original+b" ")
        with self.assertRaises(ValueError):
            self.bind()
        (self.run/"result.json").write_bytes(original)
        for stage in self.stages:
            with self.subTest(stage=stage):
                path = self.run/(stage+".abc")
                blob = path.read_bytes()
                path.write_bytes(blob+b"% drift")
                with self.assertRaises(ValueError):
                    self.bind()
                path.write_bytes(blob)

    def test_unsupported_pipeline_and_missing_logs_refused(self):
        for mutation in ("optional", "profile", "logs"):
            original = copy.deepcopy(self.receipt)
            if mutation == "optional":
                self.receipt["flags"]["enable_structural"] = True
            elif mutation == "profile":
                self.receipt["base_profile"] = processor.PROFILE
            else:
                self.receipt["rules"].pop()
            self.save()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.bind()
            self.receipt = original

    def test_unequal_incomplete_or_held_f01_never_promoted(self):
        for mutation in ("unequal", "incomplete", "held"):
            original = copy.deepcopy(self.receipt)
            if mutation == "unequal":
                self.receipt["spelling"]["readers"]["v245"]["fields"]["fields"]["rests"]["equal"] = False
            elif mutation == "incomplete":
                del self.receipt["spelling"]["readers"]["v238"]["fields"]["fields"]["rests"]
            else:
                self.receipt["spelling"]["status"] = "held"
            self.save()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.bind()
            self.receipt = original

    def test_frozen_expected_text_and_historical_source_must_match(self):
        self.freeze["cases"][0]["expected"] += "% changed"
        self.save()
        with self.assertRaises(ValueError):
            self.bind()
        self.freeze["cases"][0]["expected"] = self.stages["C1"]
        self.freeze["implementation"]["src/omr_agent/data/pdmx_processor.py"]["sha256"] = "0"*64
        self.save()
        with self.assertRaises(ValueError):
            self.bind()

    def test_recorded_formal_claim_or_stage_attribution_refused(self):
        for mutation in ("formal", "stage"):
            original = copy.deepcopy(self.receipt)
            if mutation == "formal":
                self.receipt["evaluation_eligible"] = True
            else:
                self.receipt["c2_changed"] = True
            self.save()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.bind()
            self.receipt = original


if __name__ == "__main__":
    unittest.main()
