"""PDMX intake primitives. Metadata is evidence, never a gold/split certificate."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET
import zipfile


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def relative_asset(value: str) -> str:
    """Accept a corpus-relative path without accepting traversal or drive names."""
    value = value.replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or ":" in value:
        raise ValueError(f"Unsafe corpus path: {value!r}")
    return path.as_posix()


def boolean(value) -> bool:
    return str(value).strip().lower() == "true"


def programs(value: str) -> list[int]:
    parts = value.split("-")
    return [int(p) for p in parts] if parts and all(p.isdigit() for p in parts) else []


def metadata_group(row: dict) -> str:
    p = programs(row.get("tracks", ""))
    if p and all(x == 0 for x in p):
        return "gm0_candidate"
    if p and all(0 <= x <= 7 for x in p):
        return "keyboard_family_other"
    if 0 in p:
        return "mixed_with_gm0"
    return "nonpiano" if p else "unknown"


def read_mxl(path: Path) -> tuple[str, bytes]:
    """Read the declared MusicXML root; never unpack a source archive to disk."""
    with zipfile.ZipFile(path) as archive:
        if "META-INF/container.xml" in archive.namelist():
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            roots = [e.get("full-path") for e in container.iter()
                     if e.tag.rsplit("}", 1)[-1] == "rootfile" and e.get("full-path")]
        else:
            roots = [n for n in archive.namelist()
                     if n.lower().endswith((".xml", ".musicxml")) and not n.startswith("META-INF/")]
        # Prefer the MusicXML media type when a container lists auxiliary roots.
        if len(roots) != 1:
            raise ValueError(f"Expected one MusicXML root, found {len(roots)}")
        name = relative_asset(roots[0])
        if archive.getinfo(name).file_size > 128 * 1024 * 1024:
            raise ValueError("MusicXML root exceeds intake size limit")
        return name, archive.read(name)


def xml_root(xml: str | bytes):
    root = ET.fromstring(xml)
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    if root.tag != "score-partwise":
        raise ValueError(f"Unsupported MusicXML root: {root.tag}")
    return root


PIANO = re.compile(r"\b(?:piano(?:forte)?|grand piano|upright piano|klavier|pianoforte)\b|钢琴", re.I)
OTHER = re.compile(r"harpsichord|clavichord|clavinet|cembalo|organ|keyboard|electric piano|synth", re.I)


def source_profile(xml: bytes) -> dict:
    root = xml_root(xml)
    definitions = {p.get("id"): p for p in root.findall("part-list/score-part")}
    parts = []
    for part in root.findall("part"):
        definition = definitions.get(part.get("id"))
        names = [] if definition is None else [e.text or "" for tag in
            ("part-name", "score-instrument/instrument-name") for e in definition.findall(tag)]
        midi = [] if definition is None else [int(e.text) for e in definition.findall("midi-instrument/midi-program") if e.text]
        staves = max([1] + [int(e.text) for e in part.findall("measure/attributes/staves") if e.text]
                     + [int(e.text) for e in part.findall("measure/note/staff") if e.text])
        parts.append({"id": part.get("id"), "names": names, "midi_programs_1based": midi,
                      "staves": staves, "measures": len(part.findall("measure")),
                      "lyrics": len(part.findall("measure/note/lyric"))})
    named_piano = [bool(PIANO.search(" ".join(p["names"]))) and not OTHER.search(" ".join(p["names"]))
                   and all(x == 1 for x in p["midi_programs_1based"]) for p in parts]
    if len(parts) == 1 and all(named_piano):
        group = "source_piano_solo_2staff" if parts[0]["staves"] == 2 else "source_piano_solo_other"
        if parts[0]["lyrics"]:
            group = "piano_named_with_lyrics_review"
    elif any(named_piano):
        group = "piano_multipart_review"
    elif any(OTHER.search(" ".join(p["names"])) for p in parts):
        group = "other_keyboard"
    elif parts and all(p["midi_programs_1based"] and all(x != 1 for x in p["midi_programs_1based"]) for p in parts):
        group = "source_nonpiano"
    else:
        group = "instrument_unconfirmed"
    return {"source_group": group, "parts": parts, "n_parts": len(parts),
            "total_staves": sum(p["staves"] for p in parts),
            "human_instrument_verification": "pending"}


def preservation_signature(xml: str | bytes) -> dict:
    """Strict reader-level comparison across processing conditions, not source gold.

    Includes voice, staff, rests, durations, grace, ties, notation and directions.
    IDs are retained: a re-numbering may be an equivalence requiring separate review.
    Not an engraving or exhaustive MusicXML equivalence proof.
    """
    root = xml_root(xml)
    notes, directions, attributes, part_info = [], [], [], []

    def tree(e):
        return (e.tag, tuple(sorted(e.attrib.items())), (e.text or "").strip(), tuple(tree(c) for c in e))

    for pindex, part in enumerate(root.findall("part")):
        divisions = 1
        for measure_index, measure in enumerate(part.findall("measure")):
            onset = last = Fraction(0)
            for e in measure:
                if e.tag == "attributes":
                    divisions = int(e.findtext("divisions", str(divisions)))
                    attributes.extend((pindex, measure_index, str(onset), tree(c)) for c in e if c.tag != "divisions")
                elif e.tag in ("backup", "forward"):
                    delta = Fraction(int(e.findtext("duration", "0")), divisions)
                    onset += -delta if e.tag == "backup" else delta
                elif e.tag == "direction":
                    directions.append((pindex, measure_index, str(onset), tree(e)))
                elif e.tag == "note":
                    duration = Fraction(int(e.findtext("duration", "0")), divisions)
                    chord, grace = e.find("chord") is not None, e.find("grace") is not None
                    at = last if chord else onset
                    notes.append((pindex, measure_index, str(at), str(duration),
                                  tuple(tree(c) for c in e if c.tag not in ("duration", "chord"))))
                    if not chord and not grace:
                        last = onset
                        onset += duration
        part_info.append(pindex)
    values = {"notes_rests_notation_voice_staff": notes, "directions": directions,
              "attributes": attributes, "part_count": part_info}
    return {key: {"count": len(value), "sha256": hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()} for key, value in values.items()}
