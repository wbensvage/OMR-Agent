"""Portable team commands, deliberately independent of site-packages."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .bundle import Bundle
from .contracts import ContractError
from .results import ResultArchive, SmokeRun


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("verify", "list", "smoke"):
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
    args = parser.parse_args(argv)
    try:
        if args.command == "pack-results":
            report = ResultArchive(args.run).pack(args.output)
        else:
            bundle = Bundle(args.package, data_root=args.data_root)
            if args.command == "verify":
                report = bundle.verify()
            elif args.command == "list":
                report = bundle.inventory()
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
