"""Actual bounded development-item loading, without music parsers or models."""
from __future__ import annotations

import hashlib
from pathlib import Path
import struct

from .contracts import ContractError, RESERVED_SPLITS

DEVELOPMENT_EXPOSURES = {"development_exposed", "synthetic_development"}
MAX_ITEM_BYTES = 64 * 1024 * 1024


def permit(row, role=None):
    if (row.get("held") is not False or row.get("exposure") not in DEVELOPMENT_EXPOSURES
            or "development_smoke" not in row.get("allowed_uses", [])):
        raise ContractError("development smoke is not permitted for this row")
    if row.get("split", "").casefold() in RESERVED_SPLITS:
        raise ContractError("reserved/test records cannot enter development smoke")
    if role is not None:
        if row.get("role") != role or row.get("rights_status") != "cleared_for_team":
            raise ContractError("asset role or internal-team use clearance is unsuitable")


def describe_payload(blob: bytes, path: str):
    """Inspect bytes/headers only; never claim full image or musical validation."""
    if blob.startswith(b"\x89PNG\r\n\x1a\n"):
        if len(blob) < 33 or blob[12:16] != b"IHDR":
            raise ContractError("truncated PNG header")
        width, height = struct.unpack(">II", blob[16:24])
        if width == 0 or height == 0:
            raise ContractError("invalid PNG dimensions")
        return {"kind": "png", "width": width, "height": height, "validation": "header_only"}
    if blob.startswith(b"%PDF-"):
        if len(blob) < 8 or blob[5:8] not in {b"1.0", b"1.1", b"1.2", b"1.3", b"1.4", b"1.5", b"1.6", b"1.7", b"2.0"}:
            raise ContractError("invalid PDF header")
        return {"kind": "pdf", "validation": "header_only_no_page_or_music_parse"}
    if blob.startswith(b"\xff\xd8"):
        position = 2
        while position < len(blob):
            if blob[position] != 255:
                raise ContractError("invalid JPEG header")
            while position < len(blob) and blob[position] == 255:
                position += 1
            if position >= len(blob):
                break
            marker = blob[position]
            position += 1
            if marker in {0xD9, 0xDA}:
                break
            if marker in {0x01, *range(0xD0, 0xD9)}:
                continue
            if position + 2 > len(blob):
                break
            size = int.from_bytes(blob[position:position + 2], "big")
            if size < 2 or position + size > len(blob):
                raise ContractError("truncated JPEG segment")
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                if size < 8:
                    raise ContractError("truncated JPEG frame")
                height, width = struct.unpack(">HH", blob[position + 3:position + 7])
                if not width or not height:
                    raise ContractError("invalid JPEG dimensions")
                return {"kind": "jpeg", "width": width, "height": height, "validation": "header_only"}
            position += size
        raise ContractError("JPEG dimensions not found")
    if Path(path).suffix.lower() not in {".abc", ".txt", ".json", ".jsonl", ".csv", ".xml", ".musicxml"}:
        raise ContractError("unsupported development input format")
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeError as error:
        raise ContractError("development text is not UTF-8") from error
    if not text.strip():
        raise ContractError("empty development text")
    return {"kind": "utf8_text", "characters": len(text), "validation": "text_loaded_no_music_parse"}


class PortableDataset:
    """Only explicitly selected, already-exposed development records are loadable."""

    def __init__(self, bundle):
        self.bundle = bundle
        self.records = [r for r in bundle.manifest["records"] if "smoke" in r]

    def __len__(self):
        return len(self.records)

    def _read(self, asset_id, role):
        row = self.bundle.files[asset_id]
        permit(row, role)
        if row["bytes"] > MAX_ITEM_BYTES:
            raise ContractError("development item exceeds 64 MiB loading budget")
        path = self.bundle.resolve_file(row)
        with path.open("rb") as stream:
            blob = stream.read(MAX_ITEM_BYTES + 1)
        if len(blob) != row["bytes"] or hashlib.sha256(blob).hexdigest() != row["sha256"]:
            raise ContractError("development asset changed or exceeded loading budget")
        return row, blob

    def __getitem__(self, index):
        record = self.records[index]
        permit(record)
        specification = record["smoke"]
        input_row, blob = self._read(specification["input_asset_id"], "input")
        item = {
            "record": record, "input_bytes": blob,
            "input_summary": describe_payload(blob, input_row["path"]),
            "input_descriptor": {
                key: input_row[key] for key in ("asset_id", "path", "sha256", "bytes")
            },
        }
        if "blob_pack" in input_row:
            item["input_descriptor"]["blob_pack"] = input_row["blob_pack"]
        label = specification.get("development_label_asset_id")
        if label is not None:
            label_row, label_blob = self._read(label, "development_label")
            try:
                text = label_blob.decode("utf-8-sig")
            except UnicodeError as error:
                raise ContractError("development label is not UTF-8") from error
            if not text.strip():
                raise ContractError("empty development label")
            item["development_label_text"] = text
            item["development_label_summary"] = {
                "asset_id": label_row["asset_id"], "characters": len(text),
                "sha256": label_row["sha256"],
            }
        return item
