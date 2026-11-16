"""Synthetic recognition-error model (used by E1-syn / E4, never as a substitute for real model outputs).

Each operator edits ONE token of the gold page ABC and is tagged with an error family, so we can measure
which families a reference-free judge can and cannot see:
  pitch    : pitch_step (+-1 diatonic), octave (+-7), accidental (add / drop / flip)
  rhythm   : duration (x2 or /2 of one note), drop_note (delete a note), insert_note (duplicate a note)
  structure: barline_drop (merge two bars), barline_insert (split a bar), tie_drop (remove a tie)
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

from omr_agent.abc import text as T

FAMILIES = {
    "pitch": ["pitch_step", "octave", "accidental"],
    "rhythm": ["duration", "drop_note", "insert_note"],
    "structure": ["barline_drop", "barline_insert", "tie_drop"],
}
OPS = [op for ops in FAMILIES.values() for op in ops]
FAMILY_OF = {op: fam for fam, ops in FAMILIES.items() for op in ops}


@dataclass
class Edit:
    op: str
    voice: str
    pos: int
    before: str
    after: str


def _scale_len(s: str, factor: str) -> str:
    """Multiply an ABC length suffix by 2 ('x2') or 1/2 ('/2')."""
    num, den = 1, 1
    m = re.fullmatch(r"(\d*)(/*)(\d*)", s)
    a, slashes, b = m.groups()
    if a:
        num = int(a)
    if slashes:
        den = int(b) if b else 2 ** len(slashes)
    if factor == "x2":
        num *= 2
    else:
        den *= 2
    from math import gcd
    g = gcd(num, den)
    num, den = num // g, den // g
    if den == 1:
        return "" if num == 1 else str(num)
    return ("" if num == 1 else str(num)) + "/" + ("" if den == 2 else str(den))


def _apply(body: str, op: str, rng: random.Random) -> tuple[str, int, str, str] | None:
    toks = T.tokens(body)
    notes = [t for t in toks if t.kind == "note"]
    bars = [t for t in toks if t.kind == "bar" and body[t.start:t.end] == "|"]
    if op in ("pitch_step", "octave", "accidental", "duration", "drop_note", "insert_note") and not notes:
        return None
    if op == "tie_drop":
        tied = [t for t in notes if t.groups["tie"]]
        if not tied:
            return None
        t = rng.choice(tied)
        old = body[t.start:t.end]
        return body[:t.end - 1] + body[t.end:], t.start, old, old[:-1]
    if op in ("barline_drop", "barline_insert"):
        if op == "barline_drop":
            inner = bars[:-1]  # never the final barline
            if not inner:
                return None
            t = rng.choice(inner)
            return body[:t.start] + body[t.end:], t.start, "|", ""
        if len(notes) < 2:
            return None
        t = rng.choice(notes[1:])
        return body[:t.start] + "| " + body[t.start:], t.start, "", "| "
    t = rng.choice(notes)
    g = t.groups
    old = body[t.start:t.end]
    acc, step, octs, ln, tie = g["acc"] or "", g["step"], g["oct"], g["len"], g["tie"]
    if op == "pitch_step":
        d = T.to_diatonic(step, octs) + rng.choice((-1, 1))
        new = acc + T.from_diatonic(d) + ln + tie
    elif op == "octave":
        d = T.to_diatonic(step, octs) + rng.choice((-7, 7))
        new = acc + T.from_diatonic(d) + ln + tie
    elif op == "accidental":
        if acc:
            new = rng.choice(["", "^" if acc.startswith("_") else "_"]) + step + octs + ln + tie
        else:
            new = rng.choice(["^", "_"]) + step + octs + ln + tie
    elif op == "duration":
        new = acc + step + octs + _scale_len(ln, rng.choice(("x2", "/2"))) + tie
    elif op == "drop_note":
        new = ""
    elif op == "insert_note":
        new = old + " " + old.rstrip("-")
    else:
        raise ValueError(op)
    return body[:t.start] + new + body[t.end:], t.start, old, new


def corrupt(abc: str, n_edits: int, rng: random.Random, ops: list[str] | None = None) -> tuple[str, list[Edit]]:
    """Apply n_edits random single-token edits (ops sampled uniformly from `ops`)."""
    doc = T.split(abc)
    vids = [v for v in doc.voices if any(t.kind == "note" for t in T.tokens(doc.body(v)))]
    edits: list[Edit] = []
    ops = ops or OPS
    tries = 0
    while len(edits) < n_edits and vids and tries < 20 * max(1, n_edits):
        tries += 1
        op = rng.choice(ops)
        v = rng.choice(vids)
        r = _apply(doc.body(v), op, rng)
        if r is None:
            continue
        nb, pos, before, after = r
        doc.set_body(v, nb)
        edits.append(Edit(op, v, pos, before, after))
    return T.serialize(doc), edits
