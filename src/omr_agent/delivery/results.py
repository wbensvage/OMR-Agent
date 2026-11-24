"""Development smoke ledgers and bounded, explicit result-only archives."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import uuid
import zipfile

from .bundle import file_digest
from .contracts import ContractError, RUN_SCHEMA, SHA, asset_identifier, contained, descriptor, identifier, read_json
from .dataset import PortableDataset

FIXED_ARTIFACTS = {"queue.jsonl": "queue", "terminals.jsonl": "terminal_ledger", "verification.json": "verification", "run.log": "log", "config.json": "config"}
FORBIDDEN_KEYS = {"password", "passwd", "secret", "api_key", "access_token", "refresh_token",
                  "authorization", "private_key", "reference_bytes", "reference_text",
                  "reference_abc", "private_reference"}
SECRET_PATTERN = re.compile(
    rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|"
    rb"sk-[A-Za-z0-9]{32,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)"
)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf8")


def _write(path, value):
    with path.open("xb") as stream:
        stream.write(value)


def _artifact(path, role):
    digest, size = file_digest(path)
    return {"path": path.name, "sha256": digest, "bytes": size, "role": role}


def implementation_receipt():
    folder = Path(__file__).resolve().parent
    repo = folder.parents[2]
    files = list(folder.glob("*.py")) + [repo / "scripts/paper_d_team.py"]
    return {p.relative_to(repo).as_posix(): file_digest(p)[0] for p in sorted(files)}


class SmokeRun:
    """A full record ledger; loading is explicit, bounded and development-only."""

    def __init__(self, bundle, *, code_version="content-addressed"):
        self.bundle = bundle
        self.code_version = identifier(code_version, "code_version")

    def run(self, output, *, run_id=None):
        output = Path(output).resolve()
        known_roots = {self.bundle.root}
        for package_id in self.bundle.declarations:
            known_roots.add(contained(self.bundle.data_root, package_id))
        if any(output.is_relative_to(root) for root in known_roots):
            raise ContractError("run output must be outside immutable package directories")
        if output.exists():
            raise ContractError("run output already exists; use a new directory")
        run_id = identifier(run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")
                            + uuid.uuid4().hex[:10], "run_id")
        verification = self.bundle.verify()
        dataset = PortableDataset(self.bundle)
        selected = {(r["dataset"], r["version"], r["record_id"]): i
                    for i, r in enumerate(dataset.records)}
        ledger = []
        queue = []
        for record in self.bundle.manifest["records"]:
            key = (record["dataset"], record["version"], record["record_id"])
            terminal = {"dataset": key[0], "version": key[1], "record_id": key[2],
                        "unit": record["unit"], "status": "not_selected"}
            if key in selected:
                if not verification["ok"]:
                    terminal["status"] = "blocked_verification"
                else:
                    try:
                        item = dataset[selected[key]]
                        terminal.update(status="loaded_development",
                                        input=item["input_summary"],
                                        loaded_input_bytes=len(item["input_bytes"]))
                        if "development_label_summary" in item:
                            terminal["development_label"] = item["development_label_summary"]
                        queue.append({
                            "dataset": key[0], "version": key[1], "record_id": key[2],
                            "package_id": self.bundle.package_id, "input": item["input_descriptor"],
                            "purpose": "development_input_diagnostic",
                            "training_eligible": False, "evaluation_eligible": False,
                        })
                    except (OSError, ValueError) as error:
                        terminal.update(status="failed_development", error_code="development_item_rejected")
            ledger.append(terminal)
        counts = dict(Counter(row["status"] for row in ledger))
        ok = (verification["ok"] and bool(selected)
              and counts.get("loaded_development", 0) == len(selected))
        status = "complete_development_smoke" if ok else "failed_development_smoke"
        if not selected:
            status = "no_smoke_cases"
        output.mkdir(parents=True, exist_ok=False)
        artifacts = []
        payloads = (
            ("verification.json", "verification", json_bytes({
                "schema_version": "paper-d-team-verification-summary-v1",
                "package_id": verification["package_id"], "manifest_sha256": verification["manifest_sha256"],
                "ok": verification["ok"], "expected_files": verification["expected_files"],
                "record_count": verification["record_count"], "counts": verification["counts"],
                "extra_count": verification["extra_count"], "walk_error_count": len(verification["walk_errors"]),
                "dependency_count": len(verification["dependencies"]),
                "dependencies_ok": all(d.get("report", {}).get("ok", False) for d in verification["dependencies"]),
            })),
            ("queue.jsonl", "queue", b"".join(json.dumps(r, ensure_ascii=False).encode("utf8") + b"\n" for r in queue)),
            ("terminals.jsonl", "terminal_ledger", b"".join(json.dumps(r, ensure_ascii=False).encode("utf8") + b"\n" for r in ledger)),
            ("config.json", "config", json_bytes({
                "package_id": self.bundle.package_id, "package_version": self.bundle.manifest["version"],
                "purpose": "development_input_diagnostic", "code_version": self.code_version,
                "reference_inputs_loaded": False, "music_parser_called": False,
                "renderer_called": False, "model_called": False, "formal_metric_called": False,
            })),
            ("run.log", "log", (status + "\nrecords=" + str(len(ledger))
                                + "\nselected=" + str(len(selected)) + "\n").encode("utf8")),
        )
        for name, role, blob in payloads:
            path = output / name
            _write(path, blob)
            artifacts.append(_artifact(path, role))
        run = {
            "schema_version": RUN_SCHEMA, "run_id": run_id, "status": status, "ok": ok,
            "code_version": self.code_version, "implementation_sha256": implementation_receipt(),
            "package_id": self.bundle.package_id, "package_manifest_sha256": self.bundle.manifest_sha256,
            "record_count": len(ledger), "selected_count": len(selected), "queue_count": len(queue),
            "terminal_counts": counts, "artifacts": artifacts,
            "input_asset_sha256": sorted({r["sha256"] for r in self.bundle.files.values()}),
            "scope": "development_IO_and_queue_only_not_musical_correctness_or_qualification",
            "training_eligible": False, "evaluation_eligible": False,
        }
        _write(output / "run.json", json_bytes(run))
        return run


def _check_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).casefold() in FORBIDDEN_KEYS:
                raise ContractError("credential or private-reference field is not a result artifact")
            _check_keys(child)
    elif isinstance(value, list):
        for child in value:
            _check_keys(child)


def _scan_artifact(path):
    overlap = b""
    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            if SECRET_PATTERN.search(overlap + block):
                raise ContractError("credential pattern found in result artifact")
            overlap = block[-512:]
    if path.suffix.lower() == ".json":
        _check_keys(read_json(path))
    elif path.suffix.lower() == ".jsonl":
        with path.open("r", encoding="utf8") as stream:
            for line in stream:
                if line.strip():
                    _check_keys(json.loads(line))


class ResultArchive:
    """Only declared, hash-verified outputs; raw inputs and credentials are refused."""

    def __init__(self, run_root):
        self.root = Path(run_root).resolve()
        self.run, self.run_bytes = read_json(contained(self.root, "run.json"), with_bytes=True)
        if not isinstance(self.run, dict) or self.run.get("schema_version") != RUN_SCHEMA:
            raise ContractError("unsupported run schema")
        identifier(self.run.get("run_id"), "run_id")
        expected = {"schema_version", "run_id", "status", "ok", "code_version", "implementation_sha256",
                    "package_id", "package_manifest_sha256", "record_count", "selected_count", "queue_count",
                    "terminal_counts", "artifacts", "input_asset_sha256", "scope",
                    "training_eligible", "evaluation_eligible"}
        if set(self.run) != expected:
            raise ContractError("unsupported run metadata fields")
        identifier(self.run.get("package_id"), "package_id")
        identifier(self.run.get("code_version"), "code_version")
        if not SHA.fullmatch(str(self.run.get("package_manifest_sha256", ""))):
            raise ContractError("invalid package manifest SHA")
        if self.run.get("training_eligible") is not False or self.run.get("evaluation_eligible") is not False:
            raise ContractError("run cannot grant training or evaluation eligibility")
        if self.run.get("scope") != "development_IO_and_queue_only_not_musical_correctness_or_qualification":
            raise ContractError("unsupported run scope")
        versions = self.run.get("implementation_sha256")
        if not isinstance(versions, dict) or not versions:
            raise ContractError("missing implementation SHA receipt")
        for name, digest in versions.items():
            if not isinstance(name, str) or not isinstance(digest, str) or not SHA.fullmatch(digest):
                raise ContractError("invalid implementation SHA receipt")
            contained(self.root, name)

        for key in ("record_count", "selected_count", "queue_count"):
            if type(self.run.get(key)) is not int or self.run[key] < 0:
                raise ContractError("run counts must be nonnegative integers")
        if not isinstance(self.run.get("terminal_counts"), dict):
            raise ContractError("missing terminal counts")
        if any(type(v) is not int or v < 0 for v in self.run["terminal_counts"].values()):
            raise ContractError("invalid terminal counts")
        if sum(self.run["terminal_counts"].values()) != self.run["record_count"]:
            raise ContractError("terminal counts do not cover all records")
        allowed_statuses = {"not_selected", "loaded_development", "blocked_verification", "failed_development"}
        counts = self.run["terminal_counts"]
        if not set(counts) <= allowed_statuses:
            raise ContractError("unsupported terminal status")
        if self.run["selected_count"] != self.run["record_count"] - counts.get("not_selected", 0):
            raise ContractError("selected record denominator mismatch")
        if self.run["queue_count"] != counts.get("loaded_development", 0):
            raise ContractError("queue denominator differs from loaded count")
        hashes = self.run.get("input_asset_sha256")
        if not isinstance(hashes, list) or any(not isinstance(h, str) or not SHA.fullmatch(h) for h in hashes):
            raise ContractError("missing or invalid input SHA inventory")
        self.input_hashes = set(hashes)
        _check_keys(self.run)
        if SECRET_PATTERN.search(self.run_bytes):
            raise ContractError("credential pattern in run metadata")

    def _collect(self):
        rows = self.run.get("artifacts")
        if not isinstance(rows, list) or len(rows) != len(FIXED_ARTIFACTS):
            raise ContractError("v1 accepts only the five fixed smoke receipts")
        found = set()
        paths = []
        for row in rows:
            if not isinstance(row, dict) or set(row) != {"path", "sha256", "bytes", "role"}:
                raise ContractError("unsupported artifact descriptor fields")
            descriptor(row)
            name = row["path"]
            if name not in FIXED_ARTIFACTS or row["role"] != FIXED_ARTIFACTS[name] or name in found:
                raise ContractError("v1 accepts only fixed smoke artifact paths and roles")
            path = contained(self.root, name)
            digest, size = file_digest(path)
            if digest != row["sha256"] or size != row["bytes"]:
                raise ContractError("result artifact changed")
            if digest in self.input_hashes:
                raise ContractError("raw input duplication is not a new result")
            _scan_artifact(path)
            paths.append((row, path))
            found.add(name)
        expected = set(FIXED_ARTIFACTS) | {"run.json"}
        actual = set()
        for path in self.root.rglob("*"):
            if path.is_symlink():
                raise ContractError("result tree contains a symbolic link")
            if path.is_file():
                actual.add(path.relative_to(self.root).as_posix())
        if actual != expected:
            raise ContractError("result tree contains missing or undeclared files")
        self._validate_fixed_receipts()
        return paths

    def _validate_fixed_receipts(self):
        def exact(value, keys, label):
            if not isinstance(value, dict) or set(value) != set(keys.split()):
                raise ContractError("unsupported " + label + " fields")

        def metadata(value):
            if not isinstance(value, str) or not value or len(value) > 512 or any(ord(c) < 32 for c in value):
                raise ContractError("invalid metadata label")

        def number(value):
            if type(value) is not int or value < 0:
                raise ContractError("invalid nonnegative count")

        def digest(value):
            if not isinstance(value, str) or not SHA.fullmatch(value):
                raise ContractError("invalid SHA")

        verification = read_json(self.root / "verification.json")
        exact(verification, "schema_version package_id manifest_sha256 ok expected_files record_count counts extra_count walk_error_count dependency_count dependencies_ok", "verification")
        if (verification["schema_version"] != "paper-d-team-verification-summary-v1"
                or verification["package_id"] != self.run["package_id"]
                or verification["manifest_sha256"] != self.run["package_manifest_sha256"]
                or verification["record_count"] != self.run["record_count"]):
            raise ContractError("verification binding differs from run")
        for field in ("expected_files", "record_count", "extra_count", "walk_error_count", "dependency_count"):
            number(verification[field])
        counts = verification["counts"]
        if not isinstance(counts, dict) or not set(counts) <= {"ok", "missing", "tampered", "invalid"}:
            raise ContractError("invalid file status counts")
        for value in counts.values():
            number(value)
        if sum(counts.values()) != verification["expected_files"]:
            raise ContractError("verification file denominator mismatch")
        if type(verification["dependencies_ok"]) is not bool or type(verification["ok"]) is not bool:
            raise ContractError("verification flags must be booleans")
        complete = (counts.get("ok", 0) == verification["expected_files"]
                    and verification["extra_count"] == 0 and verification["walk_error_count"] == 0
                    and verification["dependencies_ok"])
        if verification["ok"] is not complete:
            raise ContractError("verification summary status mismatch")
        config = read_json(self.root / "config.json")
        exact(config, "package_id package_version purpose code_version reference_inputs_loaded music_parser_called renderer_called model_called formal_metric_called", "config")
        identifier(config["package_version"], "package_version")
        if (config["package_id"] != self.run["package_id"] or config["code_version"] != self.run["code_version"]
                or config["purpose"] != "development_input_diagnostic"
                or any(config[k] is not False for k in ("reference_inputs_loaded", "music_parser_called", "renderer_called", "model_called", "formal_metric_called"))):
            raise ContractError("unsupported smoke configuration")
        terminals = [json.loads(line) for line in (self.root / "terminals.jsonl").read_text(encoding="utf8").splitlines() if line.strip()]
        queue = [json.loads(line) for line in (self.root / "queue.jsonl").read_text(encoding="utf8").splitlines() if line.strip()]
        if len(terminals) != self.run["record_count"] or len(queue) != self.run["queue_count"]:
            raise ContractError("result ledger/queue denominator mismatch")
        terminal_keys = []
        loaded = set()
        for row in terminals:
            basic = "dataset version record_id unit status"
            status = row.get("status") if isinstance(row, dict) else None
            fields = basic
            if status == "loaded_development":
                fields += " input loaded_input_bytes"
                if "development_label" in row:
                    fields += " development_label"
            elif status == "failed_development":
                fields += " error_code"
            elif status not in {"not_selected", "blocked_verification"}:
                raise ContractError("unsupported terminal status")
            exact(row, fields, "terminal")
            for key in ("dataset", "version", "record_id", "unit"):
                metadata(row[key])
            identity = (row["dataset"], row["version"], row["record_id"])
            terminal_keys.append(identity)
            if status == "failed_development" and row["error_code"] != "development_item_rejected":
                raise ContractError("unsupported development failure code")
            if status != "loaded_development":
                continue
            loaded.add(identity)
            number(row["loaded_input_bytes"])
            payload = row["input"]
            if not isinstance(payload, dict):
                raise ContractError("input summary must be an object")
            kind = payload.get("kind")
            if kind in {"png", "jpeg"}:
                exact(payload, "kind width height validation", "image summary")
                if payload["validation"] != "header_only":
                    raise ContractError("unsupported image validation")
                for key in ("width", "height"):
                    number(payload[key])
                    if not payload[key]:
                        raise ContractError("image dimensions must be positive")
            elif kind == "pdf":
                exact(payload, "kind validation", "PDF summary")
                if payload["validation"] != "header_only_no_page_or_music_parse":
                    raise ContractError("unsupported PDF validation")
            elif kind == "utf8_text":
                exact(payload, "kind characters validation", "text summary")
                number(payload["characters"])
                if payload["validation"] != "text_loaded_no_music_parse":
                    raise ContractError("unsupported text validation")
            else:
                raise ContractError("unsupported input summary")
            if "development_label" in row:
                label = row["development_label"]
                exact(label, "asset_id characters sha256", "development label summary")
                asset_identifier(label["asset_id"])
                number(label["characters"])
                digest(label["sha256"])
        if len(set(terminal_keys)) != len(terminals):
            raise ContractError("duplicate terminal record")
        if dict(Counter(r["status"] for r in terminals)) != self.run["terminal_counts"]:
            raise ContractError("terminal status counts differ")
        queue_keys = []
        for item in queue:
            exact(item, "dataset version record_id package_id input purpose training_eligible evaluation_eligible", "queue")
            for key in ("dataset", "version", "record_id"):
                metadata(item[key])
            queue_keys.append((item["dataset"], item["version"], item["record_id"]))
            if (item["package_id"] != self.run["package_id"] or item["purpose"] != "development_input_diagnostic"
                    or item["training_eligible"] is not False or item["evaluation_eligible"] is not False):
                raise ContractError("unsupported queue purpose")
            payload = item["input"]
            keys = "asset_id path sha256 bytes" + (" blob_pack" if isinstance(payload, dict) and "blob_pack" in payload else "")
            exact(payload, keys, "queue input")
            descriptor(payload)
            asset_identifier(payload["asset_id"])
            if payload["sha256"] not in self.input_hashes:
                raise ContractError("queue input is not in input SHA inventory")
            if "blob_pack" in payload:
                identifier(payload["blob_pack"], "blob_pack")
        if len(set(queue_keys)) != len(queue) or set(queue_keys) != loaded:
            raise ContractError("queue must contain exactly loaded input records")
        ok = verification["ok"] and bool(self.run["selected_count"]) and len(loaded) == self.run["selected_count"]
        status = "complete_development_smoke" if ok else "failed_development_smoke"
        if not self.run["selected_count"]:
            status = "no_smoke_cases"
        if self.run["ok"] is not ok or self.run["status"] != status:
            raise ContractError("run status differs from fixed receipts")
        expected_log = status + "\nrecords=" + str(self.run["record_count"]) + "\nselected=" + str(self.run["selected_count"]) + "\n"
        if (self.root / "run.log").read_text(encoding="utf8") != expected_log:
            raise ContractError("run.log differs from fixed smoke summary")

    def pack(self, output):
        output = Path(output).resolve()
        if output.is_relative_to(self.root):
            raise ContractError("result ZIP must be outside the immutable run directory")
        if output.exists():
            raise ContractError("result ZIP already exists; use a new path")
        paths = self._collect()
        output.parent.mkdir(parents=True, exist_ok=True)
        created = False
        try:
            with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
                created = True
                archive.writestr("run.json", self.run_bytes)
                for row, path in paths:
                    digest = hashlib.sha256()
                    count = 0
                    with path.open("rb") as source, archive.open(row["path"], "w") as target:
                        for block in iter(lambda: source.read(1024 * 1024), b""):
                            digest.update(block)
                            count += len(block)
                            target.write(block)
                    if digest.hexdigest() != row["sha256"] or count != row["bytes"]:
                        raise ContractError("result artifact changed while archiving")
        except BaseException:
            if created:
                output.unlink(missing_ok=True)
            raise
        digest, size = file_digest(output)
        return {"ok": True, "run_id": self.run["run_id"], "sha256": digest, "bytes": size,
                "artifact_count": len(paths), "input_raw_copied": False}
