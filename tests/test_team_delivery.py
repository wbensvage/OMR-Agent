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
from unittest.mock import patch

from omr_agent.delivery.bundle import Bundle, file_digest
from omr_agent.delivery.contracts import ContractError
from omr_agent.delivery.dataset import PortableDataset, describe_payload
from omr_agent.delivery.results import ResultArchive, SmokeRun
from omr_agent.delivery.processing import DevelopmentBatchRun, DevelopmentResultArchive
from omr_agent.delivery.planning import (M3FreezePreflight, audit_experiment_config,
                                         experiment_config_template)
from omr_agent.delivery.capability import CapabilityMatrixRun
from omr_agent.delivery.summary import aggregate_preflights
from omr_agent.delivery.registration import (audit_registration, enrich_development_evidence,
                                             registration_template)
from omr_agent.delivery.m3_handoff import (audit_holdout_overlap, authority_handoff_template,
                                           ruleset_manifest)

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

    def processor(self, text, source_group, profile, **flags):
        changed = text.replace("z2 z2", "z4")
        return {"C0": text, "C1": text, "C2": changed, "proposals": [],
                "rules": [{"status": "reader_checked_development"}] if changed != text else [],
                "reader_preserved": True, "source_group": source_group, "profile": profile, "flags": flags}

    def batch(self, output, **run_args):
        runner = DevelopmentBatchRun(Bundle(self.root), source_group="source_piano_solo_2staff",
            profile="fixture-profile", processor=self.processor, implementation={"fixture": {"sha256": "0" * 64}})
        return runner.run(output, **run_args)

    def test_processing_shards_are_disjoint_and_cover_selected_denominator(self):
        self.manifest["records"].append(dict(self.manifest["records"][0], record_id="demo-2"))
        self.save()
        first = self.batch(self.base / "batch-0", shard_index=0, shard_count=2)
        second = self.batch(self.base / "batch-1", shard_index=1, shard_count=2)
        a = {json.loads(line)["record_key"] for line in (self.base / "batch-0/inputs.jsonl").read_text().splitlines()}
        b = {json.loads(line)["record_key"] for line in (self.base / "batch-1/inputs.jsonl").read_text().splitlines()}
        self.assertFalse(a & b)
        self.assertEqual(len(a | b), 2)
        self.assertEqual(first["selected_record_count"] + second["selected_record_count"], 2)

    def test_processing_counts_declared_pages_and_work_groups(self):
        first = self.manifest["records"][0]
        first["page_context"] = {"work": "work-a", "pages": [{"page": 1}, {"page": 2}]}
        second = dict(first, record_id="demo-2")
        second["page_context"] = {"work": "work-a", "pages": [{"page": 3}]}
        self.manifest["records"].append(second)
        self.save()
        run = self.batch(self.base / "batch-pages")
        self.assertEqual(run["page_count"], 3)
        self.assertEqual(run["group_count"], 1)

    def test_processing_resume_reuses_terminal_and_configuration_change_is_rejected(self):
        output = self.base / "batch"
        first = self.batch(output)
        result = next((output / "results").glob("*/result.json"))
        before = result.stat().st_mtime_ns
        second = self.batch(output, resume=True)
        self.assertEqual(first["processed_record_count"], 1)
        self.assertEqual(second["reused_record_count"], 1)
        self.assertEqual(result.stat().st_mtime_ns, before)
        with self.assertRaisesRegex(ContractError, "configuration mismatch"):
            self.batch(output, resume=True, shard_count=2)

    def test_processing_resume_preserves_and_refuses_corrupt_completed_stage(self):
        output = self.base / "batch"
        self.batch(output)
        result = next((output / "results").glob("*/result.json"))
        c2 = result.parent / "C2.abc"
        c2.write_text("corrupt", encoding="utf8")
        original = result.read_bytes()
        with self.assertRaisesRegex(ContractError, 'preserve run'):
            self.batch(output, resume=True)
        self.assertEqual(result.read_bytes(), original)
        self.assertEqual(c2.read_text(), 'corrupt')

    def test_processing_outputs_bound_stages_and_full_axis_terminals(self):
        output = self.base / "batch"
        run = self.batch(output)
        result_path = next((output / "results").glob("*/result.json"))
        result = json.loads(result_path.read_text())
        self.assertEqual(result["processing_status"], "changed")
        for stage in ("c0", "c1", "c2"):
            digest = hashlib.sha256((result_path.parent / (stage.upper() + ".abc")).read_bytes()).hexdigest()
            self.assertEqual(result[stage + "_sha256"], digest)
        terminals = [json.loads(line) for line in (output / "terminals.jsonl").read_text().splitlines()]
        self.assertEqual(len(terminals), 2)
        self.assertEqual({row["processing_status"] for row in terminals}, {"changed", "not_started"})
        self.assertEqual(run["accepted_edit_count"], 1)
        self.assertEqual(run["proposal_count"], 0)
        self.assertEqual(run["rule_status_counts"], {"reader_checked_development": 1})
        self.assertEqual(run["judgeable_record_count"], 1)
        self.assertEqual(run["external_cost_usd"], 0)
        implementation = json.loads((output / "implementation.json").read_text())
        environment = json.loads((output / "environment.json").read_text())
        self.assertIn("fixture", implementation)
        self.assertEqual(environment["python_implementation"], "CPython")

    def test_processing_failure_timeout_and_unknown_validation_are_explicit(self):
        output = self.base / "batch-timeout"
        def timeout(*args, **kwargs):
            raise TimeoutError("fixture deadline")
        runner = DevelopmentBatchRun(Bundle(self.root), source_group="source_piano_solo_2staff",
            profile="fixture-profile", processor=timeout, implementation={"fixture": {"sha256": "0" * 64}})
        run = runner.run(output)
        result = json.loads(next((output / "results").glob("*/result.json")).read_text())
        self.assertEqual((result["processing_status"], result["validation_status"]), ("failed", "unknown"))
        self.assertEqual(result["error_code"], "timeout")
        self.assertEqual(run["judgeable_record_count"], 0)

        unknown_output = self.base / "batch-unknown"
        def unknown(text, source_group, profile, **flags):
            return {"C0": text, "C1": text, "C2": text, "proposals": [], "rules": [],
                    "reader_preserved": None}
        unknown_run = DevelopmentBatchRun(Bundle(self.root), source_group="source_piano_solo_2staff",
            profile="fixture-profile", processor=unknown, implementation={"fixture": {"sha256": "0" * 64}}).run(unknown_output)
        unknown_result = json.loads(next((unknown_output / "results").glob("*/result.json")).read_text())
        self.assertEqual(unknown_result["validation_status"], "unknown")
        self.assertEqual(unknown_run["judgeable_record_count"], 0)

    def test_processing_interrupt_keeps_full_denominator_and_does_not_retry_failure(self):
        self.manifest['records'].append(dict(self.manifest['records'][0], record_id='demo-2'))
        self.save()
        output = self.base/'batch-interrupted'
        def interrupted(*args, **kwargs):
            raise KeyboardInterrupt('fixture interruption')
        runner = DevelopmentBatchRun(Bundle(self.root), source_group='source_piano_solo_2staff',
            profile='fixture-profile', processor=interrupted, implementation={'fixture':{'sha256':'0'*64}})
        with self.assertRaises(KeyboardInterrupt):
            runner.run(output)
        run = json.loads((output/'run.json').read_bytes())
        self.assertEqual(run['status'], 'interrupted')
        self.assertEqual(run['manifest_record_count'], 3)
        terminals = [json.loads(line) for line in (output/'terminals.jsonl').read_text().splitlines()]
        self.assertEqual(sum(row['processing_status']=='failed' for row in terminals), 1)
        self.assertEqual(sum(row['processing_status']=='not_started' for row in terminals), 2)
        DevelopmentResultArchive(output).validate()
        report = self.batch(output, resume=True)
        self.assertEqual(report['reused_record_count'], 1)
        self.assertEqual(report['processing_counts']['failed'], 1)

    def test_processing_existing_lock_prevents_duplicate_resume(self):
        output = self.base/'batch-locked'
        self.batch(output)
        lock = output.with_name('.'+output.name+'.processing.lock')
        lock.write_text('{"owner":"another-owner"}')
        with self.assertRaisesRegex(ContractError, 'lock exists'):
            self.batch(output, resume=True)
        self.assertEqual(lock.read_text(), '{"owner":"another-owner"}')

    def test_development_result_archive_validates_and_rejects_tampering(self):
        output = self.base / "batch-pack"
        self.batch(output)
        report = DevelopmentResultArchive(output).pack(self.base / "batch.zip")
        self.assertTrue(report["ok"])
        self.assertFalse(report["source_image_assets_copied"])
        self.assertTrue(report["development_label_stages_included"])
        result = next((output / "results").glob("*/C2.abc"))
        result.write_text("tampered", encoding="utf8")
        with self.assertRaisesRegex(ContractError, "SHA mismatch"):
            DevelopmentResultArchive(output).validate()

    def test_development_archive_rejects_nested_unregistered_files_and_self_output(self):
        output = self.base/'batch-extra'
        self.batch(output)
        with self.assertRaisesRegex(ContractError, 'outside the run'):
            DevelopmentResultArchive(output).pack(output/'self.zip')
        self.assertFalse((output/'self.zip').exists())
        extra = output/'results'/'unregistered'
        extra.mkdir()
        (extra/'private.txt').write_text('not a declared result')
        with self.assertRaisesRegex(ContractError, 'undeclared'):
            DevelopmentResultArchive(output).pack(self.base/'extras.zip')
        self.assertFalse((self.base/'extras.zip').exists())

    def test_development_archive_requires_result_terminal_projection(self):
        output = self.base/'batch-projection'
        self.batch(output)
        result = next((output/'results').glob('*/result.json'))
        value = json.loads(result.read_bytes())
        value['accepted_edit_count'] += 1
        write_json(result, value)
        with self.assertRaisesRegex(ContractError, 'projection'):
            DevelopmentResultArchive(output).validate()

    def test_development_archive_requires_unique_result_identity(self):
        self.manifest['records'].append(dict(self.manifest['records'][0], record_id='demo-2'))
        self.save()
        output = self.base/'batch-duplicate'
        self.batch(output)
        first, second = list((output/'results').glob('*/result.json'))
        duplicate = json.loads(first.read_bytes())
        write_json(second, duplicate)
        with self.assertRaisesRegex(ContractError, 'terminal/config'):
            DevelopmentResultArchive(output).validate()

    def test_m3_preflight_has_full_denominator_and_explicit_missing_locks(self):
        output = self.base / "m3-preflight"
        report = M3FreezePreflight(Bundle(self.root),
            processor_profile="fixture-profile", source_group="source_piano_solo_2staff",
            budget_seconds=60, target_yield=1, frame_kind="natural_stratified").run(output)
        frame = [json.loads(line) for line in (output / "frame.jsonl").read_text().splitlines()]
        self.assertEqual(len(frame), 2)
        self.assertEqual(report["record_count"], 2)
        self.assertEqual(report["locks"]["independent_reference"], "missing")
        self.assertEqual(report["locks"]["identity_bridge"], "missing")
        self.assertEqual(report["status"], "blocked_before_formal_freeze")
        self.assertFalse(report["reference_opened"])

    def test_m3_preflight_refuses_output_inside_input_package(self):
        with self.assertRaisesRegex(ContractError, "outside immutable"):
            M3FreezePreflight(Bundle(self.root), processor_profile="fixture-profile",
                source_group="source_piano_solo_2staff", budget_seconds=60, target_yield=1,
                frame_kind="complex_targeted").run(self.root / "output")

    def test_m3_registration_template_preserves_isolation_and_unopened_reference(self):
        value = registration_template(Bundle(self.root))
        self.assertEqual(len(value["records"]), 2)
        by_id = {row["record_id"]: row for row in value["records"]}
        self.assertEqual(by_id["demo"]["isolation_status"], "development_only")
        self.assertEqual(by_id["metadata_only"]["isolation_status"], "metadata_only")
        self.assertEqual(by_id["demo"]["identity_bridge"]["source_asset_sha256"],
                         self.manifest["files"][0]["sha256"])
        self.assertEqual(len(by_id["demo"]["identity_bridge"]["reader_field_mappings"]), 9)
        self.assertFalse(by_id["demo"]["independent_reference"]["content_opened"])
        path = self.base / "registration.json"
        write_json(path, value)
        audit = audit_registration(Bundle(self.root), path)
        self.assertEqual(audit["identity_bridge_counts"], {"missing": 2})
        self.assertEqual(audit["independent_reference_counts"], {"missing": 2})
        self.assertFalse(audit["reference_opened"])

    def test_m3_registration_requires_resolved_bridge_and_blinded_reference(self):
        self.manifest['records'] = self.manifest['records'][:1]
        self.save()
        value = registration_template(Bundle(self.root))
        for row in value["records"]:
            row["identity_bridge"].update(status="declared", authority="fixture-owner")
            for mapping in row['identity_bridge']['reader_field_mappings']:
                mapping.update(status='verified', source_anchor='page-1/staff-1', authority='fixture-owner')
            row["independent_reference"].update(
                status="declared", reference_sha256="3" * 64, scope="clef only",
                authority="independent-reviewer", custodian="fixture-custodian",
                frozen_before_run=True, operator_blinded=True)
        path = self.base / "registration-complete.json"
        write_json(path, value)
        output = self.base / "m3-registered"
        report = M3FreezePreflight(Bundle(self.root), processor_profile="fixture-profile",
            source_group="source_piano_solo_2staff", budget_seconds=60, target_yield=1,
            frame_kind="complex_targeted", registration=path).run(output)
        self.assertTrue(report["registration_audited"])
        self.assertEqual(report["locks"]["identity_bridge"], "locked")
        self.assertEqual(report["locks"]["independent_reference"], "locked")
        self.assertFalse(report["reference_opened"])

    def test_m3_registration_enriches_reader_evidence_without_claiming_image_authority(self):
        value = registration_template(Bundle(self.root))
        registration = self.base / "registration-reader.json"
        write_json(registration, value)
        run = self.base / "batch-reader"
        fields = [mapping["field"] for mapping in value["records"][0]["identity_bridge"]["reader_field_mappings"]]
        signatures = {field: {"count": 1, "sha256": hashlib.sha256(field.encode()).hexdigest()}
                      for field in fields}
        def reader_processor(text, source_group, profile, **flags):
            readers = {version: {"field_signatures": signatures} for version in ("v238", "v245")}
            return {"C0": text, "C1": text, "C2": text, "proposals": [], "rules": [],
                    "reader_preserved": True, "task_sha256": "4" * 64,
                    "task": {"image": None, "binding_state": "declared_unverified"},
                    "baseline_readers": readers, "final_readers": readers}
        DevelopmentBatchRun(Bundle(self.root), source_group="source_piano_solo_2staff",
            profile="fixture-profile", processor=reader_processor,
            implementation={"fixture": {"sha256": "0" * 64}}).run(run)
        output = self.base / "registration-reader-enriched.json"
        report = enrich_development_evidence(Bundle(self.root), registration, run, output)
        self.assertEqual(report["record_count"], 1)
        self.assertEqual(report["reader_field_evidence_count"], 9)
        self.assertFalse(report["identity_bridge_declared"])
        enriched = json.loads(output.read_text())
        demo = next(row for row in enriched["records"] if row["record_id"] == "demo")
        evidence = demo["identity_bridge"]["reader_field_mappings"][0]["development_reader_evidence"]
        self.assertEqual(evidence["status"], "verified_c1_to_c2_only")
        self.assertFalse(evidence["image_or_pdf_authority_established"])

    def test_m3_experiment_config_stays_closed_and_metadata_is_excluded(self):
        config = experiment_config_template(
            Bundle(self.root), processor_profile="fixture-profile",
            source_group="source_piano_solo_2staff", budget_seconds=60,
            target_yield=1, frame_kind="complex_targeted")
        audit = audit_experiment_config(Bundle(self.root), config)
        self.assertFalse(audit["ready_for_formal_freeze"])
        self.assertIn("formal_sample_not_frozen", audit["blocker_codes"])
        self.assertIn("production_permission_not_granted", audit["blocker_codes"])
        self.assertFalse(audit["training_authorized"])
        registration = self.base / "registration-isolation.json"
        write_json(registration, registration_template(Bundle(self.root)))
        config_path = self.base / "m3-config.json"
        write_json(config_path, config)
        output = self.base / "m3-config-preflight"
        report = M3FreezePreflight(
            Bundle(self.root), processor_profile="fixture-profile",
            source_group="source_piano_solo_2staff", budget_seconds=60,
            target_yield=1, frame_kind="complex_targeted", registration=registration,
            experiment_config=config_path).run(output)
        self.assertTrue(report["experiment_configuration_audited"])
        self.assertEqual(report["locks"]["permissions"], "missing")
        self.assertEqual(report["production_queue_counts"]["excluded_metadata_only"], 1)
        frame = [json.loads(line) for line in (output / "frame.jsonl").read_text().splitlines()]
        metadata = next(row for row in frame if row["record_id"] == "metadata_only")
        self.assertIn("metadata_only_not_production_input", metadata["blocker_codes"])
        self.assertEqual(metadata["production_queue_status"], "excluded_metadata_only")

    def test_m3_ruleset_manifest_is_content_bound_and_not_formally_authorized(self):
        baseline = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        first = ruleset_manifest(profile="pdmx-conservative-development-v5-rest-preserving",
                                 source_group="source_piano_solo_2staff",
                                 part1_baseline=baseline, repository_root=ROOT)
        second = ruleset_manifest(profile="pdmx-conservative-development-v5-rest-preserving",
                                  source_group="source_piano_solo_2staff",
                                  part1_baseline=baseline, repository_root=ROOT)
        self.assertEqual(first["ruleset_sha256"], second["ruleset_sha256"])
        self.assertEqual([row["id"] for row in first["rules"]], ["R21", "S21", "S22", "S24"])
        self.assertEqual(first["formal_status"], "candidate_not_frozen")
        self.assertFalse(first["evaluation_eligible"])
        self.assertEqual(first["part1_semantic_contract"]["baseline_commit"], baseline)
        self.assertEqual(set(first["part1_semantic_contract"]["contract_files"]), {
            "docs/paper_d/knowledge_contract.md",
            "docs/paper_a/knowledge_inventory.json",
            "src/omr_agent/data/pdmx_knowledge.py",
        })
        self.assertTrue(all(set(row) == {"sha256"}
                            for row in first["implementation_files"].values()))
        structural = ruleset_manifest(
            profile="pdmx-conservative-development-v5-rest-preserving",
            source_group="source_piano_solo_2staff", enable_structural=True,
            part1_baseline=baseline, repository_root=ROOT)
        self.assertNotEqual(first["ruleset_sha256"], structural["ruleset_sha256"])
        self.assertEqual(structural["rules"][-1]["id"], "R51")

    def declared_m3_fixture(self, *, heldout=False):
        self.manifest['records'] = self.manifest['records'][:1]
        if heldout:
            self.manifest['records'][0].update(exposure='unseen_reserved', split='reserved')
            for asset in self.manifest['files']:
                asset['exposure'] = 'unseen_reserved'
        self.save()
        bundle = Bundle(self.root)
        registration = registration_template(bundle)
        row = registration['records'][0]
        row['identity_bridge'].update(status='declared', authority='fixture-owner')
        for mapping in row['identity_bridge']['reader_field_mappings']:
            mapping.update(status='verified', source_anchor='page1/staff1', authority='fixture-owner')
        row['independent_reference'].update(status='declared', reference_sha256='3'*64,
            scope='fixed raw9 fields', authority='fixture-reviewer', custodian='fixture-custodian',
            frozen_before_run=True, operator_blinded=True)
        return bundle, registration

    def test_m3_unseen_preflight_does_not_require_development_smoke(self):
        bundle, registration = self.declared_m3_fixture(heldout=True)
        registration_path = self.base/'registration-heldout.json'
        write_json(registration_path, registration)
        report = M3FreezePreflight(bundle, processor_profile='fixture-profile',
            source_group='source_piano_solo_2staff', budget_seconds=60, target_yield=1,
            frame_kind='post_development_heldout', registration=registration_path).run(self.base/'heldout-plan')
        self.assertEqual(report['freeze_ready_count'], 1)
        self.assertEqual(report['status'], 'blocked_before_formal_freeze')
        self.assertFalse(report['production_started'])
        self.assertFalse(report['formal_evaluation_authorized'])

    def test_m3_bridge_must_bind_actual_record_assets_and_all_fields(self):
        bundle, registration = self.declared_m3_fixture()
        bridge = registration['records'][0]['identity_bridge']
        original = bridge['source_asset_sha256']
        bridge['source_asset_sha256'] = 'f'*64
        with self.assertRaisesRegex(ContractError, 'not bound'):
            audit_registration(bundle, registration)
        bridge['source_asset_sha256'] = original
        bridge['reader_field_mappings'].pop()
        with self.assertRaisesRegex(ContractError, 'all nine'):
            audit_registration(bundle, registration)

    def test_m3_formal_sample_exposure_is_specific_to_heldout(self):
        bundle, _ = self.declared_m3_fixture()
        config = experiment_config_template(bundle, processor_profile='fixture-profile',
            source_group='source_piano_solo_2staff', budget_seconds=60, target_yield=1,
            frame_kind='complex_targeted')
        config['sample'].update(selection_status='formally_frozen', formal_record_keys=[
            'synthetic|v1|demo'])
        report = audit_experiment_config(bundle, config)
        self.assertNotIn('formal_sample_contains_development_exposed_records', report['blocker_codes'])
        config['sample']['frame_kind'] = 'post_development_heldout'
        self.assertIn('formal_sample_contains_development_exposed_records',
                      audit_experiment_config(bundle, config)['blocker_codes'])

    def test_m3_overlap_and_preflight_never_hash_sealed_reference(self):
        self.manifest['files'].append(dict(self.manifest['files'][1], asset_id='reference',
            path='sealed.abc', role='reference'))
        self.manifest['records'][0]['asset_ids'].append('reference')
        (self.root/'sealed.abc').write_text('sealed content not for preflight')
        self.save()
        bundle = Bundle(self.root)
        original = file_digest
        def guard(path):
            if Path(path).name == 'sealed.abc':
                raise AssertionError('sealed reference opened')
            return original(path)
        with patch('omr_agent.delivery.bundle.file_digest', side_effect=guard):
            report = M3FreezePreflight(bundle, processor_profile='fixture-profile',
                source_group='source_piano_solo_2staff', budget_seconds=60, target_yield=1,
                frame_kind='complex_targeted').run(self.base/'sealed-plan')
            overlap = audit_holdout_overlap(bundle, [])
        self.assertFalse(report['reference_opened'])
        self.assertFalse(overlap['reference_opened'])
        self.assertFalse(overlap['formal_holdout_accepted'])

    def test_m3_ruleset_rejects_nonexistent_part1_baseline(self):
        with self.assertRaisesRegex(ContractError, 'baseline commit/file'):
            ruleset_manifest(profile='pdmx-conservative-development-v5-rest-preserving',
                source_group='source_piano_solo_2staff', part1_baseline='f'*40, repository_root=ROOT)

    def test_m3_authority_handoff_template_keeps_all_permissions_closed(self):
        value = authority_handoff_template()
        self.assertEqual(value["identity_bridge_authority"]["status"], "awaiting_authority")
        self.assertEqual(value["unseen_reserved_package"]["status"], "not_delivered")
        self.assertFalse(value["permissions"]["production_authorized"])
        self.assertFalse(value["permissions"]["formal_evaluation_authorized"])
        self.assertFalse(value["permissions"]["training_authorized"])

    def test_m3_holdout_overlap_audit_rejects_development_relabeling(self):
        candidate_root = self.base / "candidate"
        candidate = package(candidate_root, package_id="candidate")
        candidate["records"] = [dict(candidate["records"][0], exposure="unseen_reserved",
                                     split="heldout", held=True)]
        candidate["files"] = [dict(row, exposure="unseen_reserved", held=True)
                              for row in candidate["files"]]
        write_json(candidate_root / "manifest.json", candidate)
        report = audit_holdout_overlap(Bundle(candidate_root), [Bundle(self.root)])
        self.assertEqual(report["status"], "blocked_possible_development_leakage")
        reasons = {item["blocker_code"] for item in report["blockers"]}
        self.assertIn("record_id_seen_in_development", reasons)
        self.assertIn("asset_sha_seen_in_development", reasons)
        self.assertFalse(report["formal_holdout_accepted"])

    def test_m3_config_rejects_development_records_as_formal_sample(self):
        config = experiment_config_template(
            Bundle(self.root), processor_profile="fixture-profile",
            source_group="source_piano_solo_2staff", budget_seconds=60,
            target_yield=1, frame_kind="post_development_heldout")
        key = "synthetic|v1|demo"
        config["sample"].update(selection_status="formally_frozen", formal_record_keys=[key])
        audit = audit_experiment_config(Bundle(self.root), config)
        self.assertIn("formal_sample_contains_development_exposed_records", audit["blocker_codes"])

    def test_processor_capability_matrix_covers_accept_hold_and_controls(self):
        report = CapabilityMatrixRun(source_group="source_piano_solo_2staff",
            profile="pdmx-conservative-development-v5-rest-preserving").run(self.base / "capability")
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["passed_count"], report["case_count"])
        self.assertEqual(set(report["outcome_counts"]), {"accepted_change", "held_change", "unchanged_control"})

    def test_m3_preflight_summary_aggregates_plans_and_preserves_blockers(self):
        first = self.base / "m3-a"
        second = self.base / "m3-b"
        M3FreezePreflight(Bundle(self.root), processor_profile="fixture-profile",
            source_group="source_piano_solo_2staff", budget_seconds=60, target_yield=1,
            frame_kind="complex_targeted").run(first)
        M3FreezePreflight(Bundle(self.root), processor_profile="fixture-profile",
            source_group="source_piano_solo_2staff", budget_seconds=60, target_yield=1,
            frame_kind="post_development_heldout").run(second)
        report = aggregate_preflights([first / "plan.json", second / "plan.json"], self.base / "m3-summary.json")
        self.assertEqual(report["plan_count"], 2)
        self.assertEqual(report["record_count"], 4)
        self.assertEqual(report["freeze_ready_count"], 0)
        self.assertFalse(report["reference_opened"])
        self.assertIn("identity_bridge_not_declared", report["blocker_counts"])

    def test_integrity_counts_and_real_getitem(self):
        bundle = Bundle(self.root)
        self.assertTrue(bundle.verify()["ok"])
        item = PortableDataset(bundle)[0]
        self.assertIn(b"z2 z2 A2", item["input_bytes"])
        self.assertIn("z2 z2 A2", item["development_label_text"])
        self.assertEqual(item["input_summary"]["kind"], "utf8_text")
        self.assertEqual(bundle.inventory()["actual_record_entries"], 2)

    def test_diagnose_accounts_for_all_records_and_missing_identity_bridge(self):
        report = Bundle(self.root).diagnose()
        self.assertTrue(report["ok"])
        self.assertEqual(report["record_count"], 2)
        self.assertEqual(report["record_status_counts"], {
            "development_io_ready": 1, "blocked_policy_or_scope": 1,
        })
        self.assertEqual(report["reason_counts"], {
            "no_development_loader_selection": 1,
            "development_smoke_not_allowed": 1,
        })
        self.assertEqual(report["identity_bridge_counts"], {"not_declared": 2})
        self.assertNotIn("development_label_text", str(report))

    def test_diagnose_external_metadata_and_file_failure_are_explicit(self):
        external = dict(self.manifest["records"][1], external_assets=True,
                        rights_status="unresolved")
        self.manifest["records"][1] = external
        (self.root / "input.abc").unlink()
        self.save()
        report = Bundle(self.root).diagnose()
        self.assertFalse(report["ok"])
        self.assertEqual(report["record_status_counts"], {
            "blocked_file_integrity": 1, "external_metadata_only": 1,
        })
        by_id = {row["record_id"]: row for row in report["records"]}
        self.assertIn("asset_file_missing", by_id["demo"]["reason_codes"])
        self.assertEqual(by_id["metadata_only"]["reason_codes"], [
            "external_payload_not_in_package", "no_development_loader_selection",
            "development_smoke_not_allowed",
        ])

    def test_diagnose_reports_asset_policy_blockers(self):
        row = self.manifest["files"][0]
        row.update(rights_status="unresolved", held=True, exposure="unknown",
                   allowed_uses=["inventory"])
        self.save()
        result = Bundle(self.root).diagnose()["records"][0]
        self.assertEqual(result["status"], "blocked_policy_or_scope")
        self.assertEqual(set(result["reason_codes"]), {
            "input_asset_id_rights_not_cleared", "input_asset_id_held",
            "input_asset_id_exposure_not_development",
            "input_asset_id_development_smoke_not_allowed",
        })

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
        for args in (["verify", str(self.root)], ["list", str(self.root)],
                     ["diagnose", str(self.root)]):
            result = subprocess.run(command + args, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
