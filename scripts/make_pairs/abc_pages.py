"""ABC side of page pairs: parse a work, track per-voice state, build self-contained page ABCs.

Origin: ``parse_abc`` / ``split_measures`` / ``_barline_end`` are copied from
Ma/pdf2abc/src/pdf2abc/page_dataset.py (commit 3c25b88e).  The state handling is new: pdf2abc
carried the *last* inline ``[K:..]`` as page prefix, which loses the key when the last K field
was a clef-only change (``[K:bass]``, 1.4k occurrences in the gold set).  Here key, clef, meter,
unit length, staff offset and tuplet setting are tracked separately per voice and written back
as header fields / V: clefs (continuation pages), so every page renders and parses alone.

Every modification made to a page is recorded so ``unpage`` can invert it exactly; the build
asserts that the joined pages equal the source text measure by measure (round trip).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_VOICE_SELECTOR = re.compile(r"^V:\s*([^\s%]+)\s*(?:%.*)?$")

# header fields that only carry text (title, composer, notes ...): never rendered, never labelled
TEXT_FIELDS = set("TCOAZNSHRBDFGWw")
CLEFS = {"treble", "bass", "alto", "tenor", "perc", "none", "treble-8", "treble+8", "bass-8",
         "bass+8", "bass3", "alto1", "alto2", "tenor-8", "C", "F", "G"}
_CLEF_TOKEN = re.compile(r"^(?:clef=)?(treble|bass|alto|tenor|perc)([+-]8|\d)?$")
_KEY_TOKEN = re.compile(r"^(?:[A-G][#b]?(?:m|min|minor|maj|major|ion|dor|phr|lyd|mix|aeo|loc)?|none|Hp|HP)$", re.I)


class PaginationError(RuntimeError):
    """Raised when an ABC file cannot be split into trustworthy page labels."""


@dataclass(frozen=True)
class VoiceBlock:
    selector: str
    voice_id: str
    body: str
    measures: tuple[str, ...]


@dataclass(frozen=True)
class ABCDocument:
    preamble: str
    voices: tuple[VoiceBlock, ...]

    @property
    def measure_count(self) -> int:
        counts = {len(voice.measures) for voice in self.voices}
        if len(counts) != 1:
            detail = ", ".join(f"{voice.voice_id}={len(voice.measures)}" for voice in self.voices)
            raise PaginationError(f"voice measure counts differ: {detail}")
        return counts.pop()


# --------------------------------------------------------------------------- parsing (pdf2abc)

def parse_abc(text: str) -> ABCDocument:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines(keepends=True)
    candidates: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = _VOICE_SELECTOR.match(line.rstrip("\n"))
        if match:
            candidates.append((index, match.group(1)))
    selectors: list[tuple[int, str]] = []
    for position, candidate in enumerate(candidates):
        start = candidate[0] + 1
        end = candidates[position + 1][0] if position + 1 < len(candidates) else len(lines)
        segment = lines[start:end]
        has_music = any(
            stripped and not stripped.startswith("%") and not re.match(r"^[A-Za-z]:", stripped)
            for stripped in (line.strip() for line in segment)
        )
        if has_music:
            selectors.append(candidate)
    if not selectors:
        raise PaginationError("no bare V: voice selector lines found")
    first_index = selectors[0][0]
    preamble = "".join(lines[:first_index])
    voices: list[VoiceBlock] = []
    for position, (start, voice_id) in enumerate(selectors):
        end = selectors[position + 1][0] if position + 1 < len(selectors) else len(lines)
        selector = lines[start].rstrip("\n")
        body = "".join(lines[start + 1: end])
        measures = tuple(split_measures(body))
        if not measures:
            raise PaginationError(f"voice {voice_id!r} has no measures")
        voices.append(VoiceBlock(selector, voice_id, body, measures))
    return ABCDocument(preamble, tuple(voices))


def split_measures(body: str) -> list[str]:
    """Split a voice body after barlines, retaining comments and `$` line breaks."""
    measures: list[str] = []
    buffer: list[str] = []
    has_music = False
    pending_boundary = False
    in_quote = False
    in_decoration: str | None = None
    bracket_depth = 0
    index = 0

    def flush() -> None:
        nonlocal buffer, has_music, pending_boundary
        value = "".join(buffer)
        if has_music and value.strip():
            measures.append(value)
        buffer = []
        has_music = False
        pending_boundary = False

    while index < len(body):
        char = body[index]
        if pending_boundary:
            if char.isspace() or char == "$":
                buffer.append(char)
                index += 1
                continue
            if char == "%":
                newline = body.find("\n", index)
                if newline == -1:
                    buffer.append(body[index:])
                    index = len(body)
                else:
                    buffer.append(body[index: newline + 1])
                    index = newline + 1
                continue
            flush()
            continue
        if in_quote:
            buffer.append(char)
            if char == '"' and (index == 0 or body[index - 1] != "\\"):
                in_quote = False
            index += 1
            continue
        if in_decoration is not None:
            buffer.append(char)
            if char == in_decoration:
                in_decoration = None
            index += 1
            continue
        if bracket_depth:
            buffer.append(char)
            if char == "]":
                bracket_depth -= 1
            elif char == "[":
                bracket_depth += 1
            if not char.isspace():
                has_music = True
            index += 1
            continue
        if char == "%":
            newline = body.find("\n", index)
            if newline == -1:
                buffer.append(body[index:])
                index = len(body)
            else:
                buffer.append(body[index: newline + 1])
                index = newline + 1
            continue
        if char == '"':
            in_quote = True
            buffer.append(char)
            has_music = True
            index += 1
            continue
        if char in {"!", "+"}:
            in_decoration = char
            buffer.append(char)
            has_music = True
            index += 1
            continue
        if char == "[" and index + 1 < len(body) and body[index + 1] != "|":
            bracket_depth = 1
            buffer.append(char)
            has_music = True
            index += 1
            continue
        is_barline = char == "|" or (char == ":" and index + 1 < len(body) and body[index + 1] in {"|", ":"})
        is_barline = is_barline or (char == "[" and index + 1 < len(body) and body[index + 1] == "|")
        if is_barline:
            end = _barline_end(body, index)
            buffer.append(body[index:end])
            index = end
            if has_music:
                pending_boundary = True
            continue
        buffer.append(char)
        if not char.isspace() and char != "$":
            has_music = True
        index += 1
    flush()
    return measures


def _barline_end(text: str, start: int) -> int:
    end = start
    if text.startswith(":|", start) or text.startswith("::", start) or text.startswith("[|", start):
        end += 2
    elif text[start] == "|":
        end += 1
        if end < len(text) and text[end] in "|:]":
            end += 1
    if end < len(text) and text[end] == "]":
        end += 1
    if end < len(text) and text[end] == "[" and end + 1 < len(text) and text[end + 1].isdigit():
        end += 1
    while end < len(text) and text[end].isdigit():
        end += 1
    return end


# --------------------------------------------------------------------------- header / state

def header_fields(preamble: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in preamble.splitlines():
        m = re.match(r"^([A-Za-z]):\s*(.*?)\s*$", line)
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2)
    return out


def voice_defs(preamble: str) -> dict[str, str]:
    """voice id -> the rest of its header ``V:`` definition line (e.g. 'treble')."""
    out: dict[str, str] = {}
    for line in preamble.splitlines():
        m = re.match(r"^V:\s*(\S+)\s*(.*?)\s*$", line)
        if m:
            out.setdefault(m.group(1), m.group(2))
    return out


def split_key_field(value: str) -> tuple[str | None, str | None]:
    """'Bb' -> ('Bb', None); 'bass' -> (None, 'bass'); 'Emin treble' -> ('Emin', 'treble')."""
    key = clef = None
    tokens = value.split()
    for i, tok in enumerate(tokens):
        if _CLEF_TOKEN.match(tok):
            clef = tok[5:] if tok.startswith("clef=") else tok
        elif i == 0 and _KEY_TOKEN.match(tok):
            key = tok
        elif i + 1 < len(tokens) and _KEY_TOKEN.match(tok + tokens[i + 1]) and i == 0:
            key = tok
    return key, clef


def clef_of_def(definition: str) -> str:
    for tok in definition.split():
        if _CLEF_TOKEN.match(tok):
            return tok[5:] if tok.startswith("clef=") else tok
    return "treble"


@dataclass
class VoiceState:
    key: str
    clef: str
    meter: str
    unit: str
    staff: int = 0
    tuplets: str | None = None


_INLINE = re.compile(r"\[([KMLI]):\s*([^\]]*)\]")


def advance_state(state: VoiceState, text: str) -> VoiceState:
    """Apply every inline field of ``text`` (in order) to a copy of ``state``."""
    s = VoiceState(**state.__dict__)
    for m in _INLINE.finditer(_strip_quotes_comments(text)):
        name, value = m.group(1), m.group(2).strip()
        if name == "K":
            key, clef = split_key_field(value)
            if key:
                s.key = key
            if clef:
                s.clef = clef
        elif name == "M":
            s.meter = value
        elif name == "L":
            s.unit = value
        elif name == "I":
            sm = re.match(r"staff\s+([+-]\d+)$", value)
            if sm:
                s.staff += int(sm.group(1))
            elif value.startswith("tuplets"):
                s.tuplets = value
    return s


def _strip_quotes_comments(text: str) -> str:
    text = re.sub(r"%[^\n]*", "", text)
    return re.sub(r'"[^"]*"', '""', text)


def initial_states(doc: ABCDocument) -> dict[str, VoiceState]:
    h = header_fields(doc.preamble)
    defs = voice_defs(doc.preamble)
    key, kclef = split_key_field(h.get("K", "C"))
    out = {}
    for v in doc.voices:
        d = defs.get(v.voice_id, "")
        out[v.voice_id] = VoiceState(key=key or "C", clef=clef_of_def(d) if d else (kclef or "treble"),
                                     meter=h.get("M", "none"), unit=h.get("L", "1/8"))
    return out


# --------------------------------------------------------------------------- page building

def clean_preamble(preamble: str) -> str:
    """Drop text-only header fields (title, composer, ...) and pdf2abc page comments."""
    kept = []
    for line in preamble.splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^([A-Za-z]):", s)
        if m and m.group(1) in TEXT_FIELDS:
            continue
        kept.append(line.rstrip())
    return "\n".join(kept)


def _set_header(preamble: str, name: str, value: str | None) -> str:
    """Replace (or drop when value is None) the first ``name:`` header line."""
    lines = preamble.splitlines()
    for i, line in enumerate(lines):
        if re.match(rf"^{name}:", line):
            if value is None:
                del lines[i]
            else:
                lines[i] = f"{name}:{value}"
            return "\n".join(lines)
    if value is not None:
        # insert before K: (K: must stay the last header field)
        for i, line in enumerate(lines):
            if line.startswith("K:"):
                lines.insert(i, f"{name}:{value}")
                return "\n".join(lines)
        lines.append(f"{name}:{value}")
    return "\n".join(lines)


def _set_voice_clef(preamble: str, voice_id: str, clef: str) -> str:
    lines = preamble.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^V:\s*(\S+)(.*)$", line)
        if m and m.group(1) == voice_id:
            toks = m.group(2).split()
            new = [clef if _CLEF_TOKEN.match(t) else t for t in toks]
            if not any(_CLEF_TOKEN.match(t) for t in toks):
                new.insert(0, clef)
            lines[i] = f"V:{voice_id} " + " ".join(new)
            break
    return "\n".join(lines)


_TAIL = re.compile(r"((?:\s|\$|%[^\n]*(?:\n|$))*)\Z")


def add_linebreak(measure: str) -> tuple[str, bool]:
    """Write ``$`` right after the measure's closing barline (R66 style ``|$``, ``|1$``)."""
    tail = _TAIL.search(measure)
    head, rest = measure[: tail.start()], measure[tail.start():]
    if "$" in rest:
        return measure, False
    return head + "$" + rest, True


def remove_linebreak(measure: str) -> str:
    tail = _TAIL.search(measure)
    head, rest = measure[: tail.start()], measure[tail.start():]
    assert rest.startswith("$"), repr(measure[-40:])
    return head + rest[1:]


REPEAT_SPLIT = {"|:": "|", "::": ":|", ":|:": ":|", "||:": "||", ":||:": ":||", "[|:": "[|"}
_TAIL_TOKEN = re.compile(r"([|:\[\]]+)((?:\s|\$|%[^\n]*(?:\n|$))*)\Z")


def _repeat_tail(measure: str) -> str | None:
    m = _TAIL_TOKEN.search(measure)
    return m.group(1) if m and m.group(1) in REPEAT_SPLIT else None


def _replace_tail(measure: str, old: str, new: str) -> str:
    m = _TAIL_TOKEN.search(measure)
    assert m and m.group(1) == old, (measure[-30:], old)
    return measure[: m.start(1)] + new + measure[m.end(1):]


@dataclass
class PagePlan:
    index: int            # 1-based
    count: int
    start: int            # first measure (1-based, inclusive)
    end: int              # last measure
    system_ends: list[int] = field(default_factory=list)  # absolute measure numbers ending a system


def build_page(doc: ABCDocument, clean_pre: str, plan: PagePlan) -> tuple[str, dict]:
    """Return (page ABC text, undo record)."""
    states0 = initial_states(doc)
    pre = clean_pre
    undo: dict = {"prefix": {}, "breaks": {}, "header": {}}
    vstates: dict[str, VoiceState] = {}
    for v in doc.voices:
        vstates[v.voice_id] = advance_state(states0[v.voice_id], "".join(v.measures[: plan.start - 1]))
    lead = vstates[doc.voices[0].voice_id]
    if plan.index > 1:
        h = header_fields(doc.preamble)
        hk_key, hk_clef = split_key_field(h.get("K", "C"))
        pre = _set_header(pre, "M", lead.meter)
        pre = _set_header(pre, "L", lead.unit)
        pre = _set_header(pre, "Q", None)       # tempo text is printed once, at the start of the work
        pre = _set_header(pre, "P", None)
        k_value = lead.key + (f" {hk_clef}" if hk_clef else "")
        pre = _set_header(pre, "K", k_value)
        for v in doc.voices:
            pre = _set_voice_clef(pre, v.voice_id, vstates[v.voice_id].clef)
        undo["header"] = {"M": lead.meter, "L": lead.unit, "K": k_value}
    parts = [pre, f"% omr_agent page {plan.index}/{plan.count}; measures {plan.start}-{plan.end}"]
    for v in doc.voices:
        st = vstates[v.voice_id]
        prefix_bits = []
        if plan.index > 1:
            if st.key != lead.key:
                prefix_bits.append(f"[K:{st.key}]")
            if st.meter != lead.meter:
                prefix_bits.append(f"[M:{st.meter}]")
            if st.unit != lead.unit:
                prefix_bits.append(f"[L:{st.unit}]")
            if st.staff:
                prefix_bits.append(f"[I:staff {st.staff:+d}]")
            if st.tuplets:
                prefix_bits.append(f"[I:{st.tuplets}]")
        ms = list(v.measures[plan.start - 1: plan.end])
        # a start-repeat on the page break is engraved at the start of the next page
        tail_change = None
        if plan.start > 1 and _repeat_tail(v.measures[plan.start - 2]):
            # the repeat sign goes first: an inline field before it would make the barline
            # split off an empty measure ("[I:tuplets ..] |:" counts as a bar)
            prefix_bits.insert(0, "|:")
        if plan.end < len(v.measures):
            t = _repeat_tail(ms[-1])
            if t:
                ms[-1] = _replace_tail(ms[-1], t, REPEAT_SPLIT[t])
                tail_change = [t, REPEAT_SPLIT[t]]
        undo.setdefault("tail", {})[v.voice_id] = tail_change
        prefix = " ".join(prefix_bits)
        added = []
        for k, absolute in enumerate(range(plan.start, plan.end + 1)):
            if absolute in plan.system_ends and absolute != plan.end:
                ms[k], ok = add_linebreak(ms[k])
                if ok:
                    added.append(k)
        body = "".join(ms).strip()
        if prefix:
            body = f"{prefix} {body}"
        undo["prefix"][v.voice_id] = prefix
        undo["breaks"][v.voice_id] = added
        parts.extend([v.selector, body])
    return "\n".join(parts).rstrip() + "\n", undo


def unpage(page_text: str, undo: dict) -> dict[str, list[str]]:
    """Invert build_page (boundary completions must already be stripped): voice -> measures."""
    doc = parse_abc(page_text)
    out = {}
    for v in doc.voices:
        ms = list(v.measures)
        prefix = undo["prefix"].get(v.voice_id, "")
        if prefix:
            head = ms[0].lstrip()
            if not head.startswith(prefix):
                raise PaginationError(f"voice {v.voice_id}: prefix {prefix!r} missing")
            ms[0] = head[len(prefix):].lstrip(" ")
        for k in undo["breaks"].get(v.voice_id, []):
            ms[k] = remove_linebreak(ms[k])
        tc = undo.get("tail", {}).get(v.voice_id)
        if tc:
            ms[-1] = _replace_tail(ms[-1], tc[1], tc[0])
        out[v.voice_id] = ms
    return out


def norm_measure(m: str) -> str:
    return re.sub(r"\s+", " ", m).strip()
