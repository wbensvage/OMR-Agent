"""Stat an existing raw-asset ledger without opening music or reference content."""
from __future__ import annotations

from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import stat
import time

from .contracts import ContractError, SHA, contained, relative
from .processing import _process_identity


class RawAssetInventory:
    """Produce a complete pointer ledger and current byte counts, never eligibility."""

    KINDS = ("mxl", "pdf", "mid")

    def __init__(self, ledger, *, expected_sha256, raw_root, expected_rows, budget_seconds=900):
        self.ledger = Path(ledger).resolve()
        self.raw_root = Path(raw_root).resolve()
        if not isinstance(expected_sha256, str) or not SHA.fullmatch(expected_sha256):
            raise ContractError("raw inventory requires a pinned ledger SHA")
        if type(expected_rows) is not int or expected_rows <= 0:
            raise ContractError("expected rows must be a positive integer")
        if type(budget_seconds) is not int or budget_seconds <= 0:
            raise ContractError("raw inventory budget must be a positive integer")
        self.expected_sha256 = expected_sha256
        self.expected_rows = expected_rows
        self.budget_seconds = budget_seconds

    @staticmethod
    def _write(path, value):
        temporary = path.with_name(path.name + ".next")
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
        temporary.replace(path)

    def _stat(self, name, kind, directories):
        """Observe each immutable raw directory once, without following links."""
        relative(name)
        path = Path(name)
        if path.suffix.lower() != "."+kind:
            raise ContractError("raw asset extension differs from declared kind")
        parent = path.parent.as_posix()
        if parent not in directories:
            directory = self.raw_root if parent == "." else contained(self.raw_root, parent)
            with os.scandir(directory) as entries:
                directories[parent] = {entry.name:entry for entry in entries}
        entry = directories[parent].get(path.name)
        if entry is None:
            raise FileNotFoundError(name)
        if entry.is_symlink():
            raise ContractError("raw asset symbolic link refused")
        return entry.stat(follow_symlinks=False)

    def run(self, output):
        output = Path(output).resolve()
        if output.is_relative_to(self.raw_root) or output.is_relative_to(self.ledger.parent):
            raise ContractError("inventory output must be outside immutable input directories")
        if not self.raw_root.is_dir() or not self.ledger.is_file():
            raise ContractError("raw root or pinned metadata ledger is unavailable")
        if output.exists():
            raise ContractError("inventory output exists; inspect its terminal before any successor")
        output.mkdir(parents=True)
        started = time.monotonic()
        identity = _process_identity()
        frame = dict(schema="paper-d-raw-inventory-freeze-v1", ledger=str(self.ledger),
            ledger_sha256=self.expected_sha256, raw_root=str(self.raw_root),
            expected_rows=self.expected_rows, kinds=list(self.KINDS), budget_seconds=self.budget_seconds,
            code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            pid=os.getpid(), creation_identity=identity, mode="metadata_stat_only_no_music_payload_reads")
        self._write(output/"freeze.json", frame)
        observed, statuses, unique, present, sizes = 0, Counter(), Counter(), Counter(), Counter()
        declarations, groups, seen, directories = Counter(), Counter(), {}, {}
        terminal = dict(state="FAILED", error=None, ledger_pin_verified=False)
        try:
            digest = hashlib.sha256()
            with self.ledger.open("rb") as source, (output/"asset_stat.csv").open("w", newline="", encoding="utf8") as target:
                fields = ("row_ordinal", "kind", "relative_path", "status", "bytes", "duplicate_pointer",
                          "license_declaration", "license_conflict_declaration", "upstream_no_conflict", "old_source_group")
                writer = csv.DictWriter(target, fieldnames=fields)
                writer.writeheader()
                for line in source:
                    if time.monotonic()-started > self.budget_seconds:
                        raise TimeoutError("raw path stat budget exhausted")
                    digest.update(line)
                    row = json.loads(line.decode("utf-8-sig"))
                    if row.get("row_ordinal") != observed+1 or observed >= self.expected_rows:
                        raise ContractError("pinned raw ledger ordinal/denominator differs")
                    paths = row.get("paths")
                    if not isinstance(paths, dict):
                        raise ContractError("raw ledger paths must be an object")
                    declaration = tuple(str(row.get(key, "UNKNOWN")) for key in
                        ("license_declaration", "license_conflict_declaration", "upstream_no_conflict"))
                    declarations[declaration] += 1
                    groups[str(row.get("old_source_group", "UNKNOWN"))] += 1
                    for kind in self.KINDS:
                        relative = paths.get(kind)
                        duplicate, size = False, None
                        if relative is None:
                            status = "no_declared_path"
                        elif not isinstance(relative, str):
                            status = "invalid_path"
                        else:
                            cache_key = (kind, relative)
                            if cache_key in seen:
                                status, size = seen[cache_key]
                                duplicate = True
                            else:
                                try:
                                    info = self._stat(relative, kind, directories)
                                    status = "present_stat_only" if stat.S_ISREG(info.st_mode) else "not_regular_file"
                                    size = info.st_size if status == "present_stat_only" else None
                                except FileNotFoundError:
                                    status = "missing"
                                except PermissionError:
                                    status = "stat_access_denied"
                                except ContractError:
                                    status = "invalid_path"
                                except OSError:
                                    status = "stat_error"
                                seen[cache_key] = status, size
                                unique[kind] += 1
                                if size is not None:
                                    present[kind] += 1
                                    sizes[kind] += size
                        statuses[kind+":"+status] += 1
                        writer.writerow(dict(row_ordinal=row["row_ordinal"], kind=kind,
                            relative_path=relative, status=status, bytes=size, duplicate_pointer=duplicate,
                            license_declaration=declaration[0], license_conflict_declaration=declaration[1],
                            upstream_no_conflict=declaration[2], old_source_group=row.get("old_source_group", "UNKNOWN")))
                    observed += 1
                    if observed % 1000 == 0:
                        target.flush()
                        self._write(output/"checkpoint.json", dict(state="RUNNING", rows=observed,
                            not_started_rows=self.expected_rows-observed, statuses=dict(statuses),
                            elapsed_seconds=time.monotonic()-started, creation_identity=identity))
            if observed != self.expected_rows:
                raise ContractError("raw ledger row count differs from expected denominator")
            terminal['actual_ledger_sha256'] = digest.hexdigest()
            if digest.hexdigest() != self.expected_sha256:
                raise ContractError("raw inventory metadata ledger SHA mismatch")
            terminal['ledger_pin_verified'] = True
            terminal.update(state="COMPLETE")
        except BaseException as error:
            terminal.update(state="STOP_BUDGET" if isinstance(error, TimeoutError) else "FAILED",
                            error_type=type(error).__name__, error=str(error))
            raise
        finally:
            terminal.update(schema="paper-d-raw-inventory-result-v1", rows_observed=observed,
                expected_rows=self.expected_rows, not_started_rows=self.expected_rows-observed,
                pointer_status_counts=dict(statuses), unique_declared_path_counts=dict(unique),
                present_unique_path_counts=dict(present),
                present_unique_path_bytes=dict(sizes), total_present_bytes=sum(sizes.values()),
                upstream_declaration_counts=[dict(license=key[0], conflict=key[1], no_conflict=key[2], rows=value)
                                             for key,value in declarations.items()],
                historical_source_group_counts=dict(groups), elapsed_seconds=time.monotonic()-started,
                pid=os.getpid(), creation_identity=identity, source_music_payload_reads=0, reference_payload_reads=0,
                content_hashes_computed=False, independent_works=None, qualified_pairs=0,
                training_eligible=False, formal_evaluation_eligible=False, public_release_authorized=False,
                qualification="raw_pointer_stat_only_not_content_integrity_pairing_or_new_rights_grant",
                stat_observation="Metadata observed during this directory scan; immutable raw-root assumption, not an atomic filesystem snapshot",
                raw_root=str(self.raw_root), ledger_sha256=self.expected_sha256)
            self._write(output/"result.json", terminal)
        return terminal
