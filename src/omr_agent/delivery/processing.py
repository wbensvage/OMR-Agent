"""Resumable, content-bound development processing over exposed ABC labels."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
import platform
import sys
import time
import zipfile
from uuid import uuid4

from .contracts import ContractError
from .dataset import PortableDataset


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf8")


def _sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else _canonical(value)).hexdigest()


def _json_write(path, value):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    temporary.replace(path)


def _jsonl_write(path, rows):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    temporary.replace(path)


def _record_key(record):
    return "|".join((record["dataset"], record["version"], record["record_id"]))


def _result_directory(root, record):
    prefix = hashlib.sha256(_record_key(record).encode("utf8")).hexdigest()[:12]
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in record["record_id"])
    return root / "results" / (prefix + "-" + safe[:80])


def _page_count(record):
    context = record.get("page_context", {})
    pages = context.get("pages") if isinstance(context, dict) else None
    if isinstance(pages, list):
        return len(pages)
    return 1 if context else 0


def _group_key(record):
    context = record.get("page_context", {})
    if isinstance(context, dict) and isinstance(context.get("work"), str):
        return record["dataset"] + "|" + context["work"]
    return "|".join((record["dataset"], record["version"], record["record_id"]))


def _process_identity():
    if sys.platform.startswith("linux"):
        text = Path("/proc/self/stat").read_text(encoding="ascii")
        return {"kind": "linux_proc_start_ticks", "value": int(text[text.rfind(")")+2:].split()[19])}
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        times = [wintypes.FILETIME() for _ in range(4)]
        api = ctypes.windll.kernel32
        api.GetCurrentProcess.restype = wintypes.HANDLE
        api.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)]*4
        if not api.GetProcessTimes(api.GetCurrentProcess(), *(ctypes.byref(t) for t in times)):
            raise ContractError("cannot determine processing OS creation identity")
        return {"kind": "windows_filetime", "value": (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime}
    raise ContractError("processing OS creation identity is unavailable")


@contextmanager
def _exclusive_run(output, configuration_sha256):
    lock = output.with_name("." + output.name + ".processing.lock")
    output.parent.mkdir(parents=True, exist_ok=True)
    owner = uuid4().hex
    identity = dict(pid=os.getpid(), creation_identity=_process_identity(), owner=owner,
                    configuration_sha256=configuration_sha256)
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as error:
        raise ContractError("processing lock exists; inspect PID/creation identity, never auto-retry") from error
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_canonical(identity)); stream.flush(); os.fsync(stream.fileno())
        yield identity
    finally:
        if json.loads(lock.read_bytes()).get("owner") == owner:
            lock.unlink()


def _terminals(records, completed, selected_keys):
    rows = []
    for record in records:
        key = _record_key(record)
        if key in completed:
            value = completed[key]
            rows.append({name: value[name] for name in ("record_key", "record_id", "processing_status",
                "validation_status", "qualification_status", "duration_seconds", "accepted_edit_count",
                "page_count", "group_key")})
        else:
            qualification = "development_only" if "smoke" in record else "held" if record.get("held") else "not_qualified"
            rows.append(dict(record_key=key, record_id=record["record_id"], processing_status="not_started",
                validation_status="unknown" if key in selected_keys else "NA", qualification_status=qualification,
                duration_seconds=0, accepted_edit_count=0, page_count=0, group_key=_group_key(record)))
    return rows


class DevelopmentBatchRun:
    """Orchestrate the existing processor with durable per-record terminals."""

    def __init__(self, bundle, *, source_group, profile, flags=None, processor=None, implementation=None):
        if not isinstance(source_group, str) or not source_group.strip():
            raise ValueError("source_group is required")
        self.bundle, self.source_group, self.profile = bundle, source_group, profile
        self.flags = dict(flags or {})
        allowed = {"enable_structural", "enable_spelling", "enable_decoration_aliases", "enable_letter_decorations"}
        if set(self.flags) - allowed or any(type(value) is not bool for value in self.flags.values()):
            raise ValueError("unsupported processing flags")
        self.flags = {name: bool(self.flags.get(name, False)) for name in sorted(allowed)}
        if processor is None or implementation is None:
            from omr_agent.data.pdmx_processor import implementation_manifest, process
            processor = processor or process
            implementation = implementation or implementation_manifest()
        self.processor, self.implementation = processor, implementation

    def _configuration(self, shard_index, shard_count, max_records):
        if type(shard_count) is not int or shard_count < 1:
            raise ValueError("shard_count must be a positive integer")
        if type(shard_index) is not int or not 0 <= shard_index < shard_count:
            raise ValueError("shard_index must be in [0, shard_count)")
        if max_records is not None and (type(max_records) is not int or max_records < 1):
            raise ValueError("max_records must be a positive integer")
        config = {"schema_version": "paper-d-development-processing-config-v1",
                  "package_id": self.bundle.package_id, "package_manifest_sha256": self.bundle.manifest_sha256,
                  "processor_implementation_sha256": _sha(self.implementation),
                  "orchestrator_sha256": _sha(Path(__file__).read_bytes()), "source_group": self.source_group,
                  "profile": self.profile, "flags": self.flags, "shard_index": shard_index,
                  "shard_count": shard_count, "max_records": max_records, "input_role": "development_label",
                  "purpose": "exposed_development_ABC_rule_processing"}
        config["configuration_sha256"] = _sha(config)
        return config

    def _load_completed(self, output, config):
        path = output / "config.json"
        if not path.is_file():
            raise ContractError("resume requires an existing config.json")
        if json.loads(path.read_text(encoding="utf8")) != config:
            raise ContractError("resume configuration mismatch; use a new run directory")
        if not (output / "implementation.json").is_file() or not (output / "environment.json").is_file():
            raise ContractError("resume requires implementation and environment receipts")
        if _sha(json.loads((output/'implementation.json').read_bytes())) != config['processor_implementation_sha256']:
            raise ContractError('resume implementation receipt differs')
        expected_records = {_record_key(record): record for record in self.bundle.manifest['records']}
        completed = {}
        for path in (output / "results").glob("*/result.json"):
            try:
                value = json.loads(path.read_text(encoding="utf8"))
            except (OSError, ValueError) as error:
                raise ContractError("corrupt terminal; preserve run and use a named recovery") from error
            valid = (value.get("schema_version") == "paper-d-development-record-v1"
                     and value.get("configuration_sha256") == config["configuration_sha256"]
                     and value.get("processing_status") in {"unchanged", "changed", "failed"})
            record = expected_records.get(value.get('record_key'))
            valid = valid and record is not None and path.parent == _result_directory(output, record)
            if valid and value["processing_status"] != "failed":
                for stage in ("c0", "c1", "c2"):
                    stage_path = path.parent / (stage.upper() + ".abc")
                    try:
                        valid = valid and _sha(stage_path.read_bytes()) == value.get(stage + "_sha256")
                    except OSError:
                        valid = False
            if valid and value['processing_status'] == 'failed':
                for partial in value.get('partial_stage_artifacts', []):
                    if partial.get('path') not in {'C0.abc', 'C1.abc', 'C2.abc'}:
                        valid = False
                        break
                    try:
                        valid = valid and _sha((path.parent/partial['path']).read_bytes()) == partial.get('sha256')
                    except OSError:
                        valid = False
            if not valid:
                raise ContractError("corrupt terminal/stage; preserve run and use a named recovery")
            if value["record_key"] in completed:
                raise ContractError("duplicate completed record")
            completed[value["record_key"]] = value
        return completed

    def run(self, output, *, shard_index=0, shard_count=1, max_records=None, resume=False):
        output = Path(output).resolve()
        if any(output.is_relative_to(root) for root in self.bundle.roots()):
            raise ContractError("run output must be outside immutable package directories")
        config = self._configuration(shard_index, shard_count, max_records)
        with _exclusive_run(output, config['configuration_sha256']):
            return self._run(output, shard_index=shard_index, shard_count=shard_count,
                             max_records=max_records, resume=resume)

    def _run(self, output, *, shard_index=0, shard_count=1, max_records=None, resume=False):
        output = Path(output).resolve()
        if any(output.is_relative_to(root) for root in self.bundle.roots()):
            raise ContractError("run output must be outside immutable package directories")
        config = self._configuration(shard_index, shard_count, max_records)
        if output.exists() and not resume:
            raise ContractError("run output already exists; pass resume or use a new directory")
        if not output.exists():
            if resume:
                raise ContractError("resume output directory does not exist")
            output.mkdir(parents=True)
            (output / "results").mkdir()
            _json_write(output / "config.json", config)
            _json_write(output / "implementation.json", self.implementation)
            _json_write(output / "environment.json", {
                "python_version": platform.python_version(),
                "python_implementation": platform.python_implementation(),
                "python_executable": sys.executable,
                "platform": platform.platform(),
            })
            completed = {}
        else:
            completed = self._load_completed(output, config)
        if not self.bundle.verify(sealed_references=True)["ok"]:
            raise ContractError("package verification failed before processing")
        dataset = PortableDataset(self.bundle)
        selected = [(index, record) for index, record in enumerate(dataset.records)
                    if index % shard_count == shard_index]
        if max_records is not None:
            selected = selected[:max_records]
        selected_keys = {_record_key(record) for _, record in selected}
        input_rows = []
        for index, record in selected:
            specification = record["smoke"]
            source = self.bundle.files[specification["input_asset_id"]]
            label = self.bundle.files[specification["development_label_asset_id"]]
            input_rows.append({"record_key": _record_key(record), "record_id": record["record_id"],
                               "manifest_index": index, "source_input_sha256": source["sha256"],
                               "development_label_sha256": label["sha256"], "development_label_bytes": label["bytes"]})
        _jsonl_write(output / "inputs.jsonl", input_rows)
        started, reused = time.monotonic(), 0
        interrupted = None
        _jsonl_write(output / "terminals.jsonl", _terminals(self.bundle.manifest['records'], completed, selected_keys))
        _json_write(output / "run.json", {'status':'running', 'configuration_sha256':config['configuration_sha256'],
            'manifest_record_count':len(self.bundle.manifest['records']), 'selected_record_count':len(selected),
            'training_eligible':False, 'evaluation_eligible':False})
        for index, record in selected:
            key = _record_key(record)
            if key in completed:
                reused += 1
                continue
            destination = _result_directory(output, record)
            destination.mkdir(parents=True, exist_ok=True)
            item_started = time.monotonic()
            base = {"schema_version": "paper-d-development-record-v1",
                    "configuration_sha256": config["configuration_sha256"], "record_key": key,
                    "record_id": record["record_id"], "manifest_index": index,
                    "qualification_status": "development_only"}
            _json_write(destination / "result.json", dict(base, processing_status='running',
                validation_status='unknown', pid=os.getpid(), creation_identity=_process_identity()))
            try:
                text = dataset[index]["development_label_text"]
                result = self.processor(text, self.source_group, profile=self.profile, **self.flags)
                stages = {name: result.pop(name) for name in ("C0", "C1", "C2")}
                for name, value in stages.items():
                    (destination / (name + ".abc")).write_bytes(value.encode("utf8"))
                proposals = result.pop("proposals", [])
                rule_status_counts = dict(Counter(row.get("status", "unknown")
                                                   for row in result.get("rules", [])))
                edits = sum(rule_status_counts.get(name, 0) for name in
                            ("reader_checked_development", "reader_and_drawing_checked_development"))
                preserved = result.get("reader_preserved")
                base.update(processing_status="changed" if stages["C2"] != stages["C0"] else "unchanged",
                            validation_status="pass" if preserved is True else "fail" if preserved is False else "unknown",
                            input_sha256=_sha(stages["C0"].encode()),
                            c0_sha256=_sha(stages["C0"].encode()), c1_sha256=_sha(stages["C1"].encode()),
                            c2_sha256=_sha(stages["C2"].encode()), accepted_edit_count=edits,
                            proposal_count=len(proposals), rule_status_counts=rule_status_counts,
                            page_count=_page_count(record), group_key=_group_key(record),
                            duration_seconds=round(time.monotonic() - item_started, 6), processor_result=result)
            except BaseException as error:
                interrupted = error if not isinstance(error, Exception) else None
                error_code = "interrupted" if interrupted else "timeout" if isinstance(error, TimeoutError) else "processing_error"
                base.update(processing_status="failed", validation_status="unknown", accepted_edit_count=0,
                            proposal_count=0, rule_status_counts={}, page_count=_page_count(record),
                            group_key=_group_key(record),
                            duration_seconds=round(time.monotonic() - item_started, 6),
                            error_code=error_code, error_type=type(error).__name__, error=str(error))
                base['partial_stage_artifacts'] = [dict(path=name+'.abc', sha256=_sha((destination/(name+'.abc')).read_bytes()))
                    for name in ('C0','C1','C2') if (destination/(name+'.abc')).is_file()]
            _json_write(destination / "result.json", base)
            completed[key] = base
            _jsonl_write(output / "terminals.jsonl", _terminals(self.bundle.manifest['records'], completed, selected_keys))
            if interrupted is not None:
                break
        terminals = _terminals(self.bundle.manifest['records'], completed, selected_keys)
        _jsonl_write(output / "terminals.jsonl", terminals)
        processed = [row for row in terminals if row["processing_status"] in {"changed", "unchanged", "failed"}]
        judgeable = [row for row in processed if row["validation_status"] in {"pass", "fail"}]
        aggregate_rule_statuses = Counter()
        for row in completed.values():
            aggregate_rule_statuses.update(row.get("rule_status_counts", {}))
        run = {"schema_version": "paper-d-development-processing-run-v1",
               "created_at": datetime.now(timezone.utc).isoformat(), "configuration_sha256": config["configuration_sha256"],
               "status": "interrupted" if interrupted is not None else "complete" if len(processed) == len(selected) else "incomplete",
               "ok": len(processed) == len(selected) and not any(r["processing_status"] == "failed" for r in processed),
               "manifest_record_count": len(terminals), "selected_record_count": len(selected),
               "processed_record_count": len(processed), "reused_record_count": reused,
               "processing_counts": dict(Counter(r["processing_status"] for r in terminals)),
               "validation_counts": dict(Counter(r["validation_status"] for r in terminals)),
               "qualification_counts": dict(Counter(r["qualification_status"] for r in terminals)),
               "group_count": len({r["group_key"] for r in processed}),
               "page_count": sum(r["page_count"] for r in processed),
               "judgeable_record_count": len(judgeable),
               "accepted_edit_count": sum(r["accepted_edit_count"] for r in processed),
               "proposal_count": sum(r.get("proposal_count", 0) for r in completed.values()),
               "rule_status_counts": dict(aggregate_rule_statuses),
               "processing_seconds_total": round(sum(r["duration_seconds"] for r in processed), 6),
               "wall_seconds": round(time.monotonic() - started, 6),
               "cost_basis": "local_wall_clock_seconds_no_external_paid_calls",
               "external_paid_call_count": 0, "external_cost_usd": 0,
               "scope": "exposed_development_labels_only_not_image_OMR_or_independent_evaluation",
               "training_eligible": False, "evaluation_eligible": False}
        _json_write(output / "run.json", run)
        (output / "run.log").write_text(f"status={run['status']}\nprocessed={run['processed_record_count']}\nreused={reused}\n", encoding="utf8")
        if interrupted is not None:
            raise interrupted
        return run


class DevelopmentResultArchive:
    """Validate and pack a development batch without copying source images or labels anew."""

    ROOT_FILES = {"config.json", "environment.json", "implementation.json", "inputs.jsonl",
                  "run.json", "run.log", "terminals.jsonl"}

    def __init__(self, root):
        self.root = Path(root).resolve()

    def validate(self):
        if not self.root.is_dir():
            raise ContractError("development run directory is missing")
        if any(path.is_symlink() for path in self.root.rglob("*")):
            raise ContractError("development run cannot contain symbolic links")
        actual_root = {path.name for path in self.root.iterdir() if path.is_file()}
        if actual_root != self.ROOT_FILES or not (self.root / "results").is_dir():
            raise ContractError("development run has missing or undeclared root artifacts")
        config = json.loads((self.root / "config.json").read_text(encoding="utf8"))
        run = json.loads((self.root / "run.json").read_text(encoding="utf8"))
        if run.get("schema_version") != "paper-d-development-processing-run-v1":
            raise ContractError("unsupported development run schema")
        if run.get("configuration_sha256") != config.get("configuration_sha256"):
            raise ContractError("run/config binding mismatch")
        if _sha({key: value for key, value in config.items() if key != "configuration_sha256"}) != config["configuration_sha256"]:
            raise ContractError("configuration content SHA mismatch")
        if _sha(json.loads((self.root / "implementation.json").read_text(encoding="utf8"))) != config["processor_implementation_sha256"]:
            raise ContractError("implementation receipt differs from configuration")
        inputs = [json.loads(line) for line in (self.root / "inputs.jsonl").read_text(encoding="utf8").splitlines() if line]
        terminals = [json.loads(line) for line in (self.root / "terminals.jsonl").read_text(encoding="utf8").splitlines() if line]
        if len(inputs) != run["selected_record_count"] or len(terminals) != run["manifest_record_count"]:
            raise ContractError("development run denominator mismatch")
        if len({row["record_key"] for row in inputs}) != len(inputs):
            raise ContractError("duplicate development input record")
        terminal_by_key = {row["record_key"]: row for row in terminals}
        if len(terminal_by_key) != len(terminals):
            raise ContractError("duplicate terminal record")
        input_by_key = {row["record_key"]: row for row in inputs}
        if not set(input_by_key) <= set(terminal_by_key):
            raise ContractError("input is not bound to terminal")
        if dict(Counter(row["processing_status"] for row in terminals)) != run["processing_counts"]:
            raise ContractError("processing terminal counts differ from run")
        if dict(Counter(row["validation_status"] for row in terminals)) != run["validation_counts"]:
            raise ContractError("validation terminal counts differ from run")
        if dict(Counter(row["qualification_status"] for row in terminals)) != run["qualification_counts"]:
            raise ContractError("qualification terminal counts differ from run")
        result_files = list((self.root / "results").glob("*/result.json"))
        if len(result_files) != run["processed_record_count"]:
            raise ContractError("processed result count mismatch")
        processed_keys = {row["record_key"] for row in terminals
                          if row["processing_status"] in {"changed", "unchanged", "failed"}}
        if not processed_keys <= set(input_by_key):
            raise ContractError("processed terminal not in selected inputs")
        result_keys = set()
        allowed_files = set(self.ROOT_FILES)
        allowed_directories = {"results"}
        for result_path in result_files:
            result = json.loads(result_path.read_text(encoding="utf8"))
            key = result.get("record_key")
            if key not in processed_keys or key in result_keys or result.get("configuration_sha256") != config["configuration_sha256"]:
                raise ContractError("result is not bound to terminal/config")
            result_keys.add(key)
            for field, value in terminal_by_key[key].items():
                if result.get(field) != value:
                    raise ContractError("result/terminal projection mismatch")
            if (result.get("record_id") != input_by_key[key]["record_id"]
                    or result.get("manifest_index") != input_by_key[key]["manifest_index"]):
                raise ContractError("result/input identity mismatch")
            expected = {"result.json"}
            if result['processing_status'] == 'failed':
                for partial in result.get('partial_stage_artifacts', []):
                    if partial.get('path') not in {'C0.abc','C1.abc','C2.abc'}:
                        raise ContractError('invalid partial stage path')
                    if _sha((result_path.parent/partial['path']).read_bytes()) != partial.get('sha256'):
                        raise ContractError('partial stage artifact SHA mismatch')
                    expected.add(partial['path'])
            if result["processing_status"] != "failed":
                expected |= {"C0.abc", "C1.abc", "C2.abc"}
                for stage in ("c0", "c1", "c2"):
                    path = result_path.parent / (stage.upper() + ".abc")
                    if _sha(path.read_bytes()) != result.get(stage + "_sha256"):
                        raise ContractError("stage artifact SHA mismatch")
            if {p.name for p in result_path.parent.iterdir() if p.is_file()} != expected:
                raise ContractError("record result has undeclared artifacts")
            directory = result_path.parent.relative_to(self.root).as_posix()
            allowed_directories.add(directory)
            allowed_files.update(directory + "/" + name for name in expected)
        if result_keys != processed_keys:
            raise ContractError("result identities do not cover processed terminals")
        actual_files = {path.relative_to(self.root).as_posix() for path in self.root.rglob("*") if path.is_file()}
        actual_directories = {path.relative_to(self.root).as_posix() for path in self.root.rglob("*") if path.is_dir()}
        if actual_files != allowed_files or actual_directories != allowed_directories:
            raise ContractError("development run has undeclared files or directories")
        allowed = self.ROOT_FILES | {"results"}
        if {path.name for path in self.root.iterdir()} != allowed:
            raise ContractError("development run has undeclared entries")
        return {"ok": True, "record_count": len(terminals), "selected_count": len(inputs),
                "result_count": len(result_files), "configuration_sha256": config["configuration_sha256"],
                "files": sorted(allowed_files)}

    def pack(self, output):
        report = self.validate()
        output = Path(output).resolve()
        if output.is_relative_to(self.root):
            raise ContractError("development archive output must be outside the run")
        if output.exists():
            raise ContractError("development result archive already exists")
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
            for relative in report["files"]:
                archive.write(self.root / relative, relative)
        report.update(archive_sha256=_sha(output.read_bytes()), archive_bytes=output.stat().st_size,
                      source_image_assets_copied=False, development_label_stages_included=True,
                      distribution_scope="internal_development_result_with_exposed_labels")
        return report
