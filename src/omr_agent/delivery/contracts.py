"""Versioned package contracts; validation does not certify musical correctness."""
from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath

SCHEMA = "paper-d-team-bundle-v1"
RUN_SCHEMA = "paper-d-team-run-v1"
ROLES = {"input", "development_label", "reference", "metadata", "context", "report", "license"}
RIGHTS = {"cleared_for_team", "metadata_only", "unresolved", "restricted"}
EXPOSURES = {"development_exposed", "synthetic_development", "unseen_reserved", "unknown"}
USES = {"inventory", "development_smoke", "reference_audit"}
RESERVED_SPLITS = {"test", "heldout", "held_out", "reserved"}
SHA = re.compile(r"[0-9a-f]{64}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


class ContractError(ValueError):
    """The declared package or run cannot be consumed safely."""


def string(value, name):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ContractError(f"{name}: expected nonempty string")
    return value


def identifier(value, name):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ContractError(f"{name}: invalid identifier")
    return value


def asset_identifier(value, name="asset_id"):
    if isinstance(value, str) and value.startswith("sha256:") and SHA.fullmatch(value[7:]):
        return value
    return identifier(value, name)


def strings(value, name, choices=None):
    if not isinstance(value, list):
        raise ContractError(f"{name}: expected list")
    for item in value:
        string(item, name)
    if len(value) != len(set(value)):
        raise ContractError(f"{name}: duplicates")
    if choices is not None and not set(value) <= choices:
        raise ContractError(f"{name}: unsupported value")
    return value


def relative(value):
    string(value, "path")
    if "\\" in value or ":" in value or value.startswith("/"):
        raise ContractError("path: only canonical relative POSIX paths are accepted")
    parts = PurePosixPath(value).parts
    if not parts or any(part in {".", ".."} for part in parts) or "/".join(parts) != value:
        raise ContractError("path: traversal, empty or noncanonical path")
    return value


def contained(root: Path, value: str) -> Path:
    root = root.resolve()
    relative(value)
    path = root
    for part in PurePosixPath(value).parts:
        path = path / part
        if path.is_symlink():
            raise ContractError("path: symbolic links are not package assets")
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise ContractError("path: escapes package root")
    return resolved


def descriptor(row):
    if not isinstance(row, dict):
        raise ContractError("file: expected object")
    for key in ("path", "sha256", "bytes"):
        if key not in row:
            raise ContractError(f"file: missing {key}")
    relative(row["path"])
    if not isinstance(row["sha256"], str) or not SHA.fullmatch(row["sha256"]):
        raise ContractError("file: invalid sha256")
    if type(row["bytes"]) is not int or row["bytes"] < 0:
        raise ContractError("file: bytes must be a nonnegative integer")


def _object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"JSON duplicate key: {key}")
        result[key] = value
    return result


def _invalid_number(value):
    raise ContractError("JSON non-finite number: " + value)


def read_json(path: Path, *, with_bytes=False):
    try:
        raw = path.read_bytes()
        value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_object_pairs, parse_constant=_invalid_number)
        return (value, raw) if with_bytes else value
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ContractError(f"invalid JSON: {path.name}") from error


def validate_manifest(data):
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA:
        raise ContractError("unsupported package schema_version")
    identifier(data.get("package_id"), "package_id")
    string(data.get("version"), "version")
    if data.get("data_root") != ".":
        raise ContractError("data_root must be '.'; paths are relative to package root")
    strings(data.get("allowed_uses"), "allowed_uses", USES)
    strings(data.get("forbidden_uses"), "forbidden_uses")
    if set(data["allowed_uses"]) & set(data["forbidden_uses"]):
        raise ContractError("allowed and forbidden uses conflict")
    if not isinstance(data.get("files"), list) or not isinstance(data.get("records"), list):
        raise ContractError("files and records must be lists")
    dependencies = data.get("dependencies", [])
    if not isinstance(dependencies, list):
        raise ContractError("dependencies must be a list")
    dep_ids = []
    for dep in dependencies:
        if not isinstance(dep, dict):
            raise ContractError("dependency must be an object")
        dep_ids.append(identifier(dep.get("package_id"), "dependency package_id"))
        if not isinstance(dep.get("manifest_sha256"), str) or not SHA.fullmatch(dep["manifest_sha256"]):
            raise ContractError("invalid dependency manifest sha256")
    if len(dep_ids) != len(set(dep_ids)) or data["package_id"] in dep_ids:
        raise ContractError("duplicate or self dependency")
    assets = {}
    local_paths = set()
    for row in data["files"]:
        descriptor(row)
        asset_id = asset_identifier(row.get("asset_id"))
        if asset_id.startswith("sha256:") and asset_id[7:] != row["sha256"]:
            raise ContractError("content-addressed asset_id differs from file sha256")
        if asset_id in assets:
            raise ContractError("duplicate asset_id")
        if row.get("role") not in ROLES or row.get("rights_status") not in RIGHTS:
            raise ContractError("invalid role or rights_status")
        if row.get("exposure") not in EXPOSURES or type(row.get("held")) is not bool:
            raise ContractError("invalid exposure or held flag")
        string(row.get("reference_scope"), "reference_scope")
        strings(row.get("allowed_uses"), "file allowed_uses", USES)
        if not set(row["allowed_uses"]) <= set(data["allowed_uses"]):
            raise ContractError("file uses exceed package uses")
        if row.get("training_eligible", False) is not False or row.get("evaluation_eligible", False) is not False:
            raise ContractError("v1 delivery cannot grant training or evaluation eligibility")
        blob_pack = row.get("blob_pack")
        if "blob_pack" in row:
            identifier(blob_pack, "blob_pack")
            if blob_pack not in dep_ids:
                raise ContractError("blob_pack has no bound dependency")
        else:
            if row["path"].casefold() == "manifest.json" or row["path"].casefold() in local_paths:
                raise ContractError("duplicate local path or self-hashed manifest")
            local_paths.add(row["path"].casefold())
        assets[asset_id] = row
    record_keys = set()
    for row in data["records"]:
        if not isinstance(row, dict):
            raise ContractError("record: expected object")
        for key in ("dataset", "version", "record_id", "unit", "section", "split", "reference_scope"):
            string(row.get(key), key)
        key = (row["dataset"], row["version"], row["record_id"])
        if key in record_keys:
            raise ContractError("duplicate namespaced record")
        record_keys.add(key)
        if row.get("exposure") not in EXPOSURES or type(row.get("held")) is not bool:
            raise ContractError("record: invalid exposure or held")
        if not isinstance(row.get("page_context"), dict):
            raise ContractError("page_context must be an object")
        strings(row.get("allowed_uses"), "record allowed_uses", USES)
        if not set(row["allowed_uses"]) <= set(data["allowed_uses"]):
            raise ContractError("record uses exceed package uses")
        strings(row.get("asset_ids"), "asset_ids")
        if not set(row["asset_ids"]) <= set(assets):
            raise ContractError("record references an unknown asset_id")
        if "smoke" in row:
            smoke = row["smoke"]
            if not isinstance(smoke, dict):
                raise ContractError("smoke must be an object")
            if set(smoke) - {"input_asset_id", "development_label_asset_id"}:
                raise ContractError("unsupported smoke fields")
            asset_identifier(smoke.get("input_asset_id"), "input_asset_id")
            for asset in smoke.values():
                if asset not in row["asset_ids"]:
                    raise ContractError("smoke asset is outside the record asset_ids")
    return data
