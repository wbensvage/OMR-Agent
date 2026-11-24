"""Restore archived processor text with a caller-pinned receipt; never edit originals."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

SCHEMA = "pdmx-text-stage-artifacts-v1"


def stage_artifacts(stages):
    """Bind UTF-8 text snapshots, not original encoded source-file bytes."""
    if set(stages) != {"C0", "C1", "C2"}:
        raise ValueError("Exactly C0, C1 and C2 required")
    return {
        "schema": SCHEMA,
        "encoding": "utf-8",
        "stages": {
            name: {"sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                   "bytes": len(text.encode("utf-8"))}
            for name, text in stages.items()
        },
    }


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate receipt key: " + key)
        result[key] = value
    return result


def _read_regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular archived file: " + str(path))
    return path.read_bytes()


def prepare_restore(run_directory, *, expected_result_sha256, target="C1"):
    """Verify the pinned receipt and all snapshots before returning restored bytes.

    The caller obtains expected_result_sha256 from its trusted run ledger.
    Hashes establish identity to that receipt, not independent musical correctness.
    """
    if target not in ("C0", "C1"):
        raise ValueError("Rollback target must be C0 or C1")
    if (not isinstance(expected_result_sha256, str)
            or len(expected_result_sha256) != 64
            or any(c not in "0123456789abcdef" for c in expected_result_sha256)):
        raise ValueError("A lowercase caller-pinned result SHA256 is required")
    directory = Path(run_directory)
    raw = _read_regular(directory / "result.json")
    if hashlib.sha256(raw).hexdigest() != expected_result_sha256:
        raise ValueError("Pinned result receipt SHA256 mismatch")
    receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    if not isinstance(receipt, dict) or receipt.get("result_schema") != "pdmx-development-result-v1":
        raise ValueError("Unsupported processor receipt")
    manifest = receipt.get("stage_artifacts")
    if (not isinstance(manifest, dict) or set(manifest) != {"schema", "encoding", "stages"}
            or manifest.get("schema") != SCHEMA or manifest.get("encoding") != "utf-8"):
        raise ValueError("Missing or unsupported stage artifact manifest")
    entries = manifest.get("stages")
    if not isinstance(entries, dict) or set(entries) != {"C0", "C1", "C2"}:
        raise ValueError("All three archived stages required")
    snapshots = {}
    for name in ("C0", "C1", "C2"):
        item = entries[name]
        if (not isinstance(item, dict) or set(item) != {"sha256", "bytes"}
                or type(item.get("bytes")) is not int or item["bytes"] < 0
                or not isinstance(item.get("sha256"), str)
                or len(item["sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in item["sha256"])):
            raise ValueError("Invalid stage descriptor: " + name)
        data = _read_regular(directory / (name + ".abc"))
        data.decode("utf-8", errors="strict")
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Archived stage identity mismatch: " + name)
        snapshots[name] = data
    return snapshots[target], {
        "schema": "pdmx-text-rollback-v1",
        "target": target,
        "result_sha256": expected_result_sha256,
        "from_sha256": entries["C2"]["sha256"],
        "restored_sha256": entries[target]["sha256"],
        "restored_bytes": entries[target]["bytes"],
        "all_archived_stages_verified": True,
        "scope": "archived UTF-8 processor text; no original encoding or musical truth certification",
    }


def restore_run(run_directory, output, *, expected_result_sha256, target="C1"):
    data, result = prepare_restore(
        run_directory, expected_result_sha256=expected_result_sha256, target=target)
    # Exclusive create also rejects existing outputs, including symlinks.
    with Path(output).open("xb") as stream:
        stream.write(data)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expected-result-sha256", required=True)
    parser.add_argument("--target", choices=("C0", "C1"), default="C1")
    args = parser.parse_args(argv)
    result = restore_run(args.run_directory, args.output,
                         expected_result_sha256=args.expected_result_sha256,
                         target=args.target)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
