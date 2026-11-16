"""Observable continuation state. No gold, page-generation metadata, or image oracle.

State can restore OMITTED continuation fields. An explicit new field is respected:
without visual evidence a mistaken field is indistinguishable from a genuine change.
Voice IDs must be stable. Independent-page artificial slur/tie completions are not undone.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from omr_agent.abc import text as T

_CLEF = re.compile(r"(?:clef=)?((?:treble|bass|alto|tenor)(?:[+-](?:8|15))?)(?:\s|$)")


def key_clef(value):
    clef = _CLEF.search(value)
    key = value.split()[0] if value.split() else None
    if key and (key.startswith("clef=") or _CLEF.fullmatch(key)):
        key = None
    return key, clef.group(1) if clef else None


@dataclass
class VoiceState:
    key: str = "C"
    meter: str = "none"
    unit: str = "1/8"
    clef: str = "treble"
    staff_offset: int = 0
    tuplets: str | None = None


@dataclass
class ScoreState:
    voices: dict[str, VoiceState] = field(default_factory=dict)
    pages_seen: int = 0

    def observe(self, abc: str):
        doc = T.split(abc)
        declarations = doc.voice_decls()
        for vid in doc.voices:
            s = self.voices.setdefault(vid, VoiceState())
            # Each input is a standalone ABC page. Relative staff directives start
            # from that page's declared staff, rather than accumulating page prefixes.
            s.staff_offset = 0
            s.tuplets = None
            key, clef = key_clef(doc.header_field("K") or "")
            if key:
                s.key = key
            if clef:
                s.clef = clef
            decl = _CLEF.search(declarations.get(vid, ""))
            if decl:
                s.clef = decl.group(1)
            s.meter = doc.header_field("M") or s.meter
            s.unit = doc.header_field("L") or s.unit
            # Strip annotations/comments before interpreting state fields.
            body = re.sub(r'"[^"\n]*"|%[^\n]*', '', doc.body(vid))
            for m in re.finditer(r"\[([KMLI]):\s*([^\]]*)\]", body):
                tag, value = m.group(1), m.group(2).strip()
                if tag == "K":
                    key, clef = key_clef(value)
                    if key:
                        s.key = key
                    if clef:
                        s.clef = clef
                elif tag == "M":
                    s.meter = value
                elif tag == "L":
                    s.unit = value
                elif value.startswith("staff "):
                    s.staff_offset += int(value.split()[1])
                elif value.startswith("tuplets"):
                    s.tuplets = value
        self.pages_seen += 1

    def restore_missing(self, abc: str) -> tuple[str, list[dict]]:
        doc = T.split(abc)
        if not self.voices or not doc.voices:
            return abc, []
        unknown = set(doc.voices) - set(self.voices)
        if unknown:
            return abc, [{"abstain": "unknown_voice_mapping", "voices": sorted(unknown)}]
        log = []
        first = self.voices[next(iter(doc.voices))]
        for tag, attr in (("K", "key"), ("M", "meter"), ("L", "unit")):
            if doc.header_field(tag) is None:
                # Conflicting per-voice states require inline fields, not one global guess.
                values = {getattr(self.voices[v], attr) for v in doc.voices}
                if len(values) != 1:
                    log.append({"abstain": "divergent_voice_state", "field": tag})
                    continue
                doc.set_header_field(tag, getattr(first, attr))
                log.append({"field": tag, "value": getattr(first, attr)})
        declarations = doc.voice_decls()
        for vid in doc.voices:
            if not _CLEF.search(declarations.get(vid, "")):
                # Do not manufacture a missing voice declaration: require stable headers.
                idx = next((i for i, line in enumerate(doc.header)
                            if re.match(rf"^V:\s*{re.escape(vid)}(?:\s|$)", line)), None)
                if idx is not None:
                    doc.header[idx] += " " + self.voices[vid].clef
                    log.append({"voice": vid, "field": "clef", "value": self.voices[vid].clef})
        return (T.serialize(doc) if log else abc), log
