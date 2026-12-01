"""Portable team commands, deliberately independent of site-packages."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .bundle import Bundle
from .contracts import ContractError
from .results import ResultArchive, SmokeRun
from .processing import DevelopmentBatchRun, DevelopmentResultArchive
from .planning import (M3FreezePreflight, audit_experiment_config,
                       write_experiment_config_template)
from .capability import CapabilityMatrixRun
from .summary import aggregate_preflights
from .registration import audit_registration, enrich_development_evidence, write_registration_template
from .m3_handoff import (audit_holdout_overlap, write_authority_handoff_template,
                         write_ruleset_manifest)
from .raw_inventory import RawAssetInventory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    raw_inventory = commands.add_parser("raw-inventory")
    raw_inventory.add_argument("ledger", type=Path)
    raw_inventory.add_argument("--ledger-sha256", required=True)
    raw_inventory.add_argument("--raw-root", type=Path, required=True)
    raw_inventory.add_argument("--expected-rows", type=int, required=True)
    raw_inventory.add_argument("--budget-seconds", type=int, default=900)
    raw_inventory.add_argument("--output", type=Path, required=True)
    for name in ("verify", "list", "diagnose", "smoke"):
        command = commands.add_parser(name)
        command.add_argument("package", type=Path, help="Directory containing manifest.json")
        command.add_argument("--data-root", type=Path, help="Sibling-package root; defaults to package parent")
        if name == "smoke":
            command.add_argument("--output", type=Path, required=True, help="New run directory outside input packages")
            command.add_argument("--run-id")
            command.add_argument("--code-version", default="content-addressed")
    results = commands.add_parser("pack-results")
    results.add_argument("run", type=Path)
    results.add_argument("--output", type=Path, required=True)
    process = commands.add_parser("process-development")
    process.add_argument("package", type=Path)
    process.add_argument("--data-root", type=Path)
    process.add_argument("--output", type=Path, required=True)
    process.add_argument("--source-group", required=True)
    process.add_argument("--profile", default="pdmx-conservative-development-v5-rest-preserving")
    process.add_argument("--shard-index", type=int, default=0)
    process.add_argument("--shard-count", type=int, default=1)
    process.add_argument("--max-records", type=int)
    process.add_argument("--resume", action="store_true")
    process.add_argument("--enable-structural", action="store_true")
    process.add_argument("--enable-spelling", action="store_true")
    process.add_argument("--enable-decoration-aliases", action="store_true")
    process.add_argument("--enable-letter-decorations", action="store_true")
    pack_development = commands.add_parser("pack-development-results")
    pack_development.add_argument("run", type=Path)
    pack_development.add_argument("--output", type=Path, required=True)
    freeze = commands.add_parser("m3-freeze-preflight")
    freeze.add_argument("package", type=Path)
    freeze.add_argument("--data-root", type=Path)
    freeze.add_argument("--output", type=Path, required=True)
    freeze.add_argument("--source-group", required=True)
    freeze.add_argument("--profile", default="pdmx-conservative-development-v5-rest-preserving")
    freeze.add_argument("--budget-seconds", required=True, type=int)
    freeze.add_argument("--target-yield", required=True, type=int)
    freeze.add_argument("--frame-kind", required=True,
                        choices=("natural_stratified", "complex_targeted", "post_development_heldout"))
    freeze.add_argument("--registration", type=Path,
                        help="Declaration-only identity/reference registry; reference content is never opened")
    freeze.add_argument("--experiment-config", type=Path,
                        help="Audited sample/method/budget/permission declaration")
    config_template = commands.add_parser("m3-experiment-config-template")
    config_template.add_argument("package", type=Path)
    config_template.add_argument("--data-root", type=Path)
    config_template.add_argument("--output", type=Path, required=True)
    config_template.add_argument("--profile", required=True)
    config_template.add_argument("--source-group", required=True)
    config_template.add_argument("--budget-seconds", required=True, type=int)
    config_template.add_argument("--target-yield", required=True, type=int)
    config_template.add_argument("--frame-kind", required=True,
                                 choices=("natural_stratified", "complex_targeted",
                                          "post_development_heldout"))
    config_audit = commands.add_parser("m3-experiment-config-audit")
    config_audit.add_argument("package", type=Path)
    config_audit.add_argument("config", type=Path)
    config_audit.add_argument("--data-root", type=Path)
    ruleset = commands.add_parser("m3-ruleset-manifest")
    ruleset.add_argument("--output", type=Path, required=True)
    ruleset.add_argument("--profile", default="pdmx-conservative-development-v5-rest-preserving")
    ruleset.add_argument("--source-group", required=True)
    ruleset.add_argument("--part1-baseline", required=True)
    ruleset.add_argument("--enable-structural", action="store_true")
    ruleset.add_argument("--enable-spelling", action="store_true")
    ruleset.add_argument("--enable-decoration-aliases", action="store_true")
    ruleset.add_argument("--enable-letter-decorations", action="store_true")
    handoff = commands.add_parser("m3-authority-handoff-template")
    handoff.add_argument("--output", type=Path, required=True)
    overlap = commands.add_parser("m3-holdout-overlap-audit")
    overlap.add_argument("candidate", type=Path)
    overlap.add_argument("--against-package", type=Path, action="append", required=True)
    overlap.add_argument("--data-root", type=Path)
    overlap.add_argument("--output", type=Path)
    registration_template = commands.add_parser("m3-registration-template")
    registration_template.add_argument("package", type=Path)
    registration_template.add_argument("--data-root", type=Path)
    registration_template.add_argument("--output", type=Path, required=True)
    registration_audit = commands.add_parser("m3-registration-audit")
    registration_audit.add_argument("package", type=Path)
    registration_audit.add_argument("registration", type=Path)
    registration_audit.add_argument("--data-root", type=Path)
    registration_enrich = commands.add_parser("m3-registration-enrich-development")
    registration_enrich.add_argument("package", type=Path)
    registration_enrich.add_argument("registration", type=Path)
    registration_enrich.add_argument("run", type=Path)
    registration_enrich.add_argument("--data-root", type=Path)
    registration_enrich.add_argument("--output", type=Path, required=True)
    capability = commands.add_parser("processor-capability-matrix")
    capability.add_argument("--output", type=Path, required=True)
    capability.add_argument("--source-group", default="source_piano_solo_2staff")
    capability.add_argument("--profile", default="pdmx-conservative-development-v5-rest-preserving")
    summary = commands.add_parser("m3-preflight-summary")
    summary.add_argument("plans", nargs="+", type=Path)
    summary.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "raw-inventory":
            report = RawAssetInventory(args.ledger, expected_sha256=args.ledger_sha256,
                raw_root=args.raw_root, expected_rows=args.expected_rows,
                budget_seconds=args.budget_seconds).run(args.output)
        elif args.command == "pack-results":
            report = ResultArchive(args.run).pack(args.output)
        elif args.command == "pack-development-results":
            report = DevelopmentResultArchive(args.run).pack(args.output)
        elif args.command == "m3-freeze-preflight":
            report = M3FreezePreflight(Bundle(args.package, data_root=args.data_root),
                processor_profile=args.profile, source_group=args.source_group,
                budget_seconds=args.budget_seconds, target_yield=args.target_yield,
                frame_kind=args.frame_kind, registration=args.registration,
                experiment_config=args.experiment_config).run(args.output)
        elif args.command == "m3-experiment-config-template":
            report = write_experiment_config_template(
                Bundle(args.package, data_root=args.data_root), args.output,
                processor_profile=args.profile, source_group=args.source_group,
                budget_seconds=args.budget_seconds, target_yield=args.target_yield,
                frame_kind=args.frame_kind)
        elif args.command == "m3-experiment-config-audit":
            report = audit_experiment_config(
                Bundle(args.package, data_root=args.data_root), args.config)
        elif args.command == "m3-ruleset-manifest":
            report = write_ruleset_manifest(
                args.output, profile=args.profile, source_group=args.source_group,
                part1_baseline=args.part1_baseline,
                enable_structural=args.enable_structural, enable_spelling=args.enable_spelling,
                enable_decoration_aliases=args.enable_decoration_aliases,
                enable_letter_decorations=args.enable_letter_decorations)
        elif args.command == "m3-authority-handoff-template":
            report = write_authority_handoff_template(args.output)
        elif args.command == "m3-holdout-overlap-audit":
            report = audit_holdout_overlap(
                Bundle(args.candidate, data_root=args.data_root),
                [Bundle(path, data_root=args.data_root) for path in args.against_package])
            if args.output:
                if args.output.exists():
                    raise ContractError("M3 overlap audit output already exists")
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        elif args.command == "m3-registration-template":
            report = write_registration_template(Bundle(args.package, data_root=args.data_root), args.output)
        elif args.command == "m3-registration-audit":
            report = audit_registration(Bundle(args.package, data_root=args.data_root), args.registration)
        elif args.command == "m3-registration-enrich-development":
            report = enrich_development_evidence(
                Bundle(args.package, data_root=args.data_root), args.registration, args.run, args.output)
        elif args.command == "processor-capability-matrix":
            report = CapabilityMatrixRun(source_group=args.source_group,
                                         profile=args.profile).run(args.output)
        elif args.command == "m3-preflight-summary":
            report = aggregate_preflights(args.plans, args.output)
        elif args.command == "process-development":
            flags = {name: getattr(args, name) for name in ("enable_structural", "enable_spelling",
                     "enable_decoration_aliases", "enable_letter_decorations")}
            report = DevelopmentBatchRun(Bundle(args.package, data_root=args.data_root),
                source_group=args.source_group, profile=args.profile, flags=flags).run(
                args.output, shard_index=args.shard_index, shard_count=args.shard_count,
                max_records=args.max_records, resume=args.resume)
        else:
            bundle = Bundle(args.package, data_root=args.data_root)
            if args.command == "verify":
                report = bundle.verify()
            elif args.command == "list":
                report = bundle.inventory()
            elif args.command == "diagnose":
                report = bundle.diagnose()
            else:
                report = SmokeRun(bundle, code_version=args.code_version).run(args.output, run_id=args.run_id)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report.get("ok", True) else 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"ok": False, "command": args.command,
                          "error_type": type(error).__name__, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
