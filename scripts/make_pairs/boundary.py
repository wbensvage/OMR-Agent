"""Copied from Ma/pdf2abc/src/pdf2abc/page_boundary.py (commit 3c25b88e); import path adapted.

Page-boundary completion for page-level ABC (MEMORY #2, #10, #25, #28).

omr_agent change (2026-11-12): a dangling slur / hairpin / trill line whose visible part is a
single note (the page's first note for a stray close, its last note for a stray open) is
dropped instead of completed, since '(x)' or a zero-length hairpin cannot be engraved
(abcm2ps: "multi-staves slurs not treated yet" / nothing drawn).  Octave brackets are always
completed.  Deletions are applied char by char from the end, so offsets stay valid.

A page cut out of a whole work can start inside a slur / hairpin / octave bracket and end
inside one, or end on a note tied into the next page.  For a page-level task the page ABC is
the gold and must stand on its own, so:

* an unmatched ``)`` on the page gets a ``(`` inserted before the voice's earliest event;
* an unmatched ``(`` gets a ``)`` inserted after the voice's last event;
* an unmatched ``!name)!`` / ``!name(!`` decoration span (hairpins, 8va, trills) gets its
  partner inserted the same way;
* a tie ``-`` on the last event of the page (tie into the next page) is dropped (#10);
* never create ``((x))``: if the earliest event already opens a slur, the ``(`` goes before the
  next event that does not, and if no such event precedes the stray ``)``, the stray ``)`` is
  dropped instead (#25).  Every change is returned as a record so ``strip_completions`` can
  undo it exactly (join tool, whole-work comparison).

Only page-level files are touched; whole-work ABC is never completed (#28).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .abc_pages import PaginationError, parse_abc

SPAN_NAMES = {"<", ">", "crescendo", "diminuendo", "8va", "8vb", "15ma", "15mb", "trill"}
OCTAVE_SPANS = {"8va", "8vb", "15ma", "15mb"}  # never dropped: they change the pitch being read
SPAN_OPEN_RE = re.compile(r"!([^!\s]*)\(!")
SPAN_CLOSE_RE = re.compile(r"!([^!\s]*)\)!")
EVENT_START_RE = re.compile(r"[_^=]*[A-Ga-g]|[zxZX](?![A-Za-z])|\[(?![A-Za-z]:)")
DURATION_RE = re.compile(r"[,']*(?:\d+)?(?:/+\d*)*(?:>+|<+)?")


@dataclass
class Event:
    start: int  # index of the first char of the event (accidental / letter / '[')
    end: int    # index just past the duration (before any tie '-')


def _scan(body: str):
    """Yield (index, char, state) for chars outside quotes, decorations, fields, comments."""

    quoted = decorated = comment = False
    bracket = 0
    i = 0
    while i < len(body):
        c = body[i]
        if comment:
            if c == "\n":
                comment = False
        elif quoted:
            if c == '"':
                quoted = False
        elif decorated:
            if c == "!":
                decorated = False
        elif bracket:
            if c == "]":
                bracket -= 1
            yield i, c, "field"
        elif c == "%":
            comment = True
        elif c == '"':
            quoted = True
        elif c == "!":
            decorated = True
        elif c == "[" and i + 2 < len(body) and body[i + 1].isalpha() and body[i + 2] == ":":
            bracket = 1
        else:
            yield i, c, "music"
        i += 1


def _events(body: str) -> list[Event]:
    """Note / rest / chord events in reading order (grace notes inside ``{}`` excluded)."""

    music = {i for i, c, state in _scan(body) if state == "music"}
    events: list[Event] = []
    grace = 0
    i = 0
    while i < len(body):
        if i not in music:
            i += 1
            continue
        c = body[i]
        if c == "{":
            grace += 1
            i += 1
            continue
        if c == "}":
            grace = max(0, grace - 1)
            i += 1
            continue
        if grace:
            i += 1
            continue
        m = EVENT_START_RE.match(body, i)
        if not m:
            i += 1
            continue
        start = i
        if body[i] == "[":
            close = body.find("]", i)
            if close < 0:
                i += 1
                continue
            j = close + 1
        else:
            j = m.end()
        d = DURATION_RE.match(body, j)
        end = d.end() if d else j
        events.append(Event(start, end))
        i = max(end, i + 1)
    return events


def _slur_balance(body: str) -> tuple[list[int], list[int]]:
    """Return (positions of unmatched ')' , positions of unmatched '(')."""

    stack: list[int] = []
    stray_close: list[int] = []
    chars = list(_scan(body))
    for k, (i, c, state) in enumerate(chars):
        if state != "music":
            continue
        if c == "(":
            nxt = body[i + 1] if i + 1 < len(body) else ""
            if nxt.isdigit():
                continue  # tuplet
            stack.append(i)
        elif c == ")":
            if stack:
                stack.pop()
            else:
                stray_close.append(i)
    return stray_close, stack


def _span_balance(body: str) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """Unmatched decoration spans: ([(pos, name) of stray closes], [(pos, name) of stray opens])."""

    open_stack: dict[str, list[int]] = {}
    stray_close: list[tuple[int, str]] = []
    for m in re.finditer(r"!([^!\s]*)([()])!", body):
        name, kind = m.group(1), m.group(2)
        if name not in SPAN_NAMES:
            continue  # '!' also delimits text; only real span decorations are paired
        if kind == "(":
            open_stack.setdefault(name, []).append(m.start())
        else:
            if open_stack.get(name):
                open_stack[name].pop()
            else:
                stray_close.append((m.start(), name))
    stray_open = [(p, n) for n, ps in open_stack.items() for p in ps]
    return stray_close, stray_open


def _bar_index(body: str, pos: int) -> int:
    """1-based bar number of ``pos`` inside the voice body (barlines counted outside fields)."""

    bars = 1
    for i, c, state in _scan(body):
        if i >= pos:
            break
        if state == "music" and c == "|":
            bars += 1
    return bars


def complete_voice(body: str, voice_id: str) -> tuple[str, list[dict]]:
    """Complete one voice body; returns (new body, fix records)."""

    fixes: list[dict] = []
    events = _events(body)
    if not events:
        return body, fixes
    edits: list[tuple[int, str, str]] = []  # (position, kind, text) ; kind insert|delete

    # --- tie into the next page: drop the trailing '-' of the last event
    last = events[-1]
    tail = body[last.end:]
    m = re.match(r"\s*-", tail)
    if m and not re.search(r"[A-Ga-gzxZX\[]", body[last.end + m.end():]):
        dash = last.end + m.end() - 1
        edits.append((dash, "delete", "-"))
        fixes.append({"voice": voice_id, "kind": "tie_dropped", "bar": _bar_index(body, dash), "offset": dash})

    # --- slurs
    stray_close, stray_open = _slur_balance(body)
    for pos in stray_close:
        placed = False
        if sum(ev.start < pos for ev in events) <= 1:
            # omr_agent: only the page's first note is under the slur -> a one-note slur
            # '(x)' cannot be drawn; drop the dangling ')' instead
            edits.append((pos, "delete", ")"))
            fixes.append({"voice": voice_id, "kind": "slur_close_dropped", "bar": _bar_index(body, pos), "offset": pos})
            continue
        for ev in events:
            if ev.start > pos:
                break
            before = body[:ev.start].rstrip()
            if before.endswith("(") and not re.search(r"\(\d+(?::\d*)*$", before):
                continue  # would create '((x'
            edits.append((ev.start, "insert", "("))
            fixes.append({"voice": voice_id, "kind": "slur_open_inserted", "bar": _bar_index(body, ev.start), "offset": ev.start, "event": events.index(ev)})
            placed = True
            break
        if not placed:
            edits.append((pos, "delete", ")"))
            fixes.append({"voice": voice_id, "kind": "slur_close_dropped", "bar": _bar_index(body, pos), "offset": pos})
    for pos in stray_open:
        if sum(ev.start > pos for ev in events) <= 1:
            # omr_agent: the slur would cover only the page's last note -> drop the '('
            edits.append((pos, "delete", "("))
            fixes.append({"voice": voice_id, "kind": "slur_open_dropped", "bar": _bar_index(body, pos), "offset": pos})
            continue
        edits.append((last.end, "insert", ")"))
        fixes.append({"voice": voice_id, "kind": "slur_close_inserted", "bar": _bar_index(body, last.end), "offset": last.end, "event": len(events) - 1})

    # --- decoration spans (hairpins, 8va, trill lines)
    span_close, span_open = _span_balance(body)
    for pos, name in span_close:
        if name not in OCTAVE_SPANS and sum(ev.start < pos for ev in events) <= 1:
            # omr_agent: hairpin / trill line over the first note only -> drop the dangling close
            tok = f"!{name})!"
            for k in range(len(tok)):
                edits.append((pos + k, "delete", tok[k]))
            fixes.append({"voice": voice_id, "kind": "span_close_dropped", "name": name, "bar": _bar_index(body, pos), "offset": pos})
            continue
        edits.append((events[0].start, "insert", f"!{name}(!"))
        fixes.append({"voice": voice_id, "kind": "span_open_inserted", "name": name, "bar": _bar_index(body, events[0].start), "offset": events[0].start, "event": 0})
    for pos, name in span_open:
        if name not in OCTAVE_SPANS and sum(ev.start > pos for ev in events) <= 1:
            tok = f"!{name}(!"
            for k in range(len(tok)):
                edits.append((pos + k, "delete", tok[k]))
            fixes.append({"voice": voice_id, "kind": "span_open_dropped", "name": name, "bar": _bar_index(body, pos), "offset": pos})
            continue
        # the closing decoration attaches to the last event: put it right before that event
        edits.append((last.start, "insert", f"!{name})!"))
        fixes.append({"voice": voice_id, "kind": "span_close_inserted", "name": name, "bar": _bar_index(body, last.start), "offset": last.start, "event": len(events) - 1})

    # apply edits from the end so earlier offsets stay valid; at equal positions apply inserts in order
    out = body
    for pos, kind, text in sorted(edits, key=lambda e: (-e[0], 0 if e[1] == "delete" else 1)):
        if kind == "delete":
            assert out[pos] == text, (out[pos], text)
            out = out[:pos] + out[pos + 1:]
        else:
            out = out[:pos] + text + out[pos:]
    return out, fixes


def complete_page(text: str) -> tuple[str, list[dict]]:
    """Complete every voice of a page ABC; returns (new text, fix records)."""

    doc = parse_abc(text)
    parts = [doc.preamble.rstrip("\n")]
    fixes: list[dict] = []
    for v in doc.voices:
        new_body, fx = complete_voice(v.body, v.voice_id)
        fixes.extend(fx)
        parts.append(v.selector)
        parts.append(new_body.rstrip("\n"))
    return "\n".join(parts).rstrip() + "\n", fixes


def _remove_before(body: str, pos: int, token: str) -> str | None:
    """Remove ``token`` if it sits immediately before ``pos`` (spaces allowed in between)."""
    k = pos
    while k > 0 and body[k - 1] == " ":
        k -= 1
    if body[k - len(token):k] == token:
        return body[:k - len(token)] + body[k:]
    return None


def strip_completions(text: str, fixes: list[dict]) -> str:
    """Undo ``complete_page`` on ``text`` (the completed gold page, or an agent's edit of it).

    Insertions are located by the event ordinal recorded at completion time; if the token is
    no longer adjacent to that event (the agent rewrote the bar) nothing is removed."""

    if not fixes:
        return text
    doc = parse_abc(text)
    parts = [doc.preamble.rstrip("\n")]
    for v in doc.voices:
        body = v.body
        mine = [f for f in fixes if f["voice"] == v.voice_id]
        # removals first (the completed text has them), innermost-last so ordinals stay valid
        for f in sorted(mine, key=lambda f: -f.get("event", 0)):
            evs = _events(body)
            if not evs:
                break
            k = min(f.get("event", 0), len(evs) - 1)
            ev = evs[k]
            if f["kind"] == "slur_open_inserted":
                new = _remove_before(body, ev.start, "(")
            elif f["kind"] == "span_open_inserted":
                new = _remove_before(body, ev.start, f"!{f['name']}(!")
            elif f["kind"] == "span_close_inserted":
                new = _remove_before(body, ev.start, f"!{f['name']})!")
            elif f["kind"] == "slur_close_inserted":
                new = body[:ev.end] + body[ev.end + 1:] if body[ev.end:ev.end + 1] == ")" else None
            else:
                new = None
            if new is not None:
                body = new
        # then re-insert what was dropped
        for f in mine:
            if f["kind"] == "tie_dropped":
                evs = _events(body)
                if evs:
                    e = evs[-1].end
                    body = body[:e] + "-" + body[e:]
            elif f["kind"] == "slur_close_dropped":
                off = min(f["offset"], len(body))
                body = body[:off] + ")" + body[off:]
        parts.append(v.selector)
        parts.append(body.rstrip("\n"))
    return "\n".join(parts).rstrip() + "\n"
