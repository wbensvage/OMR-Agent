"""Lightweight, loss-free ABC text model: header + per-voice bodies, and a note/rest/bar tokenizer that
skips annotations ("..."), decorations (!...!), inline fields ([K:...], [I:...]) and comments.

This is deliberately *not* a full ABC parser (abc2xml is the reference reader); it only needs to locate
tokens precisely enough to (a) apply controlled edits (corruption model, repair operators) and
(b) stitch pages. serialize(split(t)) == t is guaranteed and unit-tested.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FIELD = re.compile(r"^[A-Za-z]:|^%")
VLINE = re.compile(r"^V:\s*(\S+)")
# spans that must never be edited / tokenized as music
MASK = re.compile(r'"[^"\n]*"|![^!\n]*!|\[[A-Za-z]:[^\]\n]*\]|%[^\n]*|\+[^+\n]*\+')
NOTE = re.compile(r"(?P<acc>\^\^|\^|__|_|=)?(?P<step>[A-Ga-g])(?P<oct>[,']*)(?P<len>\d*(?:/+\d*)?)(?P<tie>-?)")
REST = re.compile(r"(?P<rest>[zxZX])(?P<len>\d*(?:/+\d*)?)")
BAR = re.compile(r"\|\]|\|\||\[\||\|:|:\|\]?|::|\|")


@dataclass
class AbcDoc:
    header: list[str]
    voices: dict[str, list[str]]           # voice id -> body lines (first line is the "V:id" line)
    trailer: list[str] = field(default_factory=list)
    original: str | None = None
    original_shape: tuple | None = None

    def shape(self):
        return (tuple(self.header),tuple((v,tuple(lines)) for v,lines in self.voices.items()),tuple(self.trailer))

    def body(self, vid: str) -> str:
        return "\n".join(self.voices[vid][1:])

    def set_body(self, vid: str, text: str) -> None:
        self.voices[vid] = [self.voices[vid][0]] + text.split("\n")

    def header_field(self, key: str) -> str | None:
        for ln in self.header:
            if ln.startswith(key + ":"):
                return ln[len(key) + 1:].strip()
        return None

    def set_header_field(self, key: str, value: str | None) -> None:
        idx = [i for i, ln in enumerate(self.header) if ln.startswith(key + ":")]
        if value is None:
            for i in reversed(idx):
                del self.header[i]
            return
        if idx:
            self.header[idx[0]] = f"{key}:{value}"
        else:  # K: must stay last before voice declarations; insert just before K:
            k = next((i for i, ln in enumerate(self.header) if ln.startswith("K:")), len(self.header))
            self.header.insert(k, f"{key}:{value}")

    def voice_decls(self) -> dict[str, str]:
        out = {}
        for ln in self.header:
            m = VLINE.match(ln)
            if m:
                out[m.group(1)] = ln
        return out


def split(text: str) -> AbcDoc:
    lines = text.split("\n")
    first_music = next((i for i, ln in enumerate(lines) if ln.strip() and not FIELD.match(ln)), len(lines))
    vstart = next((i for i in range(first_music - 1, -1, -1) if VLINE.match(lines[i])), None)
    def original(doc):
        doc.original=text
        doc.original_shape=doc.shape()
        return doc
    # Rokot and other profiles use inline voice selectors, possibly interleaved.
    # Keep original text for lossless no-op serialisation; edits produce block voices.
    protected=[m.span() for m in re.finditer(r'"[^"\n]*"|![^!\n]*!|%[^\n]*',text)]
    inline=[m for m in re.finditer(r'\[V:\s*([^\s\]]+)\s*\]',text)
            if not any(a<=m.start()<b for a,b in protected)]
    if inline:
        start=vstart if vstart is not None and re.fullmatch(r'V:\s*\S+\s*',lines[vstart]) else first_music
        header=lines[:start]
        body='\n'.join(lines[start:])
        protected=[m.span() for m in re.finditer(r'"[^"\n]*"|![^!\n]*!|%[^\n]*',body)]
        selectors=[m for m in re.finditer(r'\[V:\s*([^\s\]]+)\s*\]|^V:\s*([^\s%]+)\s*(?:%[^\n]*)?$',body,re.M)
                   if not any(a<=m.start()<b for a,b in protected)]
        current=next((VLINE.match(line).group(1) for line in header if VLINE.match(line)),'1')
        chunks={}
        pos=0
        for m in selectors:
            if body[pos:m.start()].strip():
                chunks.setdefault(current,[]).append(body[pos:m.start()])
            current=m.group(1) or m.group(2)
            chunks.setdefault(current,[])
            pos=m.end()
        chunks.setdefault(current,[]).append(body[pos:])
        voices={v:[f'V:{v}']+'\n'.join(p.strip('\n') for p in parts if p.strip()).split('\n')
                for v,parts in chunks.items()}
        return original(AbcDoc(header,voices))
    if vstart is None:  # single-voice tune without V: in the body
        return original(AbcDoc(lines[:first_music], {"1": ["V:1"] + lines[first_music:]} if first_music < len(lines) else {}))
    header = lines[:vstart]
    voices: dict[str, list[str]] = {}
    cur = None
    for ln in lines[vstart:]:
        m = VLINE.match(ln)
        if m and ln.strip() == f"V:{m.group(1)}" or (m and cur is None):
            cur = m.group(1)
            # the same voice may appear in several blocks; keep them in one list in order
            if cur in voices:
                voices[cur].append("%%__VBLOCK__")
            else:
                voices[cur] = [ln]
            continue
        voices[cur].append(ln)
    return original(AbcDoc(header, voices))


def serialize(doc: AbcDoc) -> str:
    if doc.original is not None and doc.shape()==doc.original_shape:
        return doc.original
    out = list(doc.header)
    for vid, lines in doc.voices.items():
        for ln in lines:
            out.append(f"V:{vid}" if ln == "%%__VBLOCK__" else ln)
    return "\n".join(out + doc.trailer)


def masked_ranges(s: str) -> list[tuple[int, int]]:
    return [m.span() for m in MASK.finditer(s)]


@dataclass
class Tok:
    kind: str        # note | rest | bar
    start: int
    end: int
    groups: dict


def tokens(s: str) -> list[Tok]:
    """Notes, rests and barlines of a voice body, in order, outside masked spans."""
    masks = masked_ranges(s)
    out: list[Tok] = []
    i, mi = 0, 0
    n = len(s)
    while i < n:
        while mi < len(masks) and masks[mi][1] <= i:
            mi += 1
        if mi < len(masks) and masks[mi][0] <= i < masks[mi][1]:
            i = masks[mi][1]
            continue
        for kind, rx in (("bar", BAR), ("note", NOTE), ("rest", REST)):
            m = rx.match(s, i)
            if m and m.end() > i:
                out.append(Tok(kind, m.start(), m.end(), m.groupdict()))
                i = m.end()
                break
        else:
            i += 1
    return out


# --- pitch codec ------------------------------------------------------------------------------------
STEPS = "CDEFGAB"


def to_diatonic(step: str, octs: str) -> int:
    """ABC 'C' = C4 (middle C). Returns 7*octave + step index."""
    octave = 4 if step.isupper() else 5
    octave += octs.count("'") - octs.count(",")
    return 7 * octave + STEPS.index(step.upper())


def from_diatonic(d: int) -> str:
    octave, idx = divmod(d, 7)
    letter = STEPS[idx]
    if octave >= 5:
        return letter.lower() + "'" * (octave - 5)
    return letter + "," * (4 - octave)


def bar_count(body: str) -> int:
    return sum(1 for t in tokens(body) if t.kind == "bar")
