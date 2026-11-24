"""Small initial registry, adapted from fapvar std_one S21/S22/S24 and R21.

These are toolchain compatibility repairs, not general musical error correction.
Only body music is edited; quotes/comments/inline fields are protected.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from omr_agent.abc import text as T


@dataclass(frozen=True)
class Rule:
    id: str
    source: str
    layer: str
    kind: str
    pattern: str
    replacement: str
    description: str

    def check(self, abc):
        doc=T.split(abc)
        return [{'rule':self.id,'voice':v,'n':n} for v in doc.voices
                if (n:=self.apply_body(doc.body(v))[1])]

    def repair(self, abc):
        return repair(abc,rule_ids=[self.id])

    def apply_body(self, body: str) -> tuple[str, int]:
        # Whole ABC fields (especially lyrics) are not music; preserve them verbatim.
        field_spans = [m.span() for m in re.finditer(r"(?m)^[A-Za-z]:[^\n]*", body)]
        protected = [m.span() for m in re.finditer(r'"[^"\n]*"|%[^\n]*|\[[A-Za-z]:[^\]\n]*\]', body)]
        protected += field_spans
        hits = [m for m in re.finditer(self.pattern, body)
                if not any(m.start() < b and m.end() > a for a, b in protected)]
        for m in reversed(hits):
            body = body[:m.start()] + m.expand(self.replacement) + body[m.end():]
        return body, len(hits)


RULES = (
    Rule("R21", "fapvar edit_rules R21", "toolchain", "fix", r"!courtesy!", "",
         "Remove unsupported courtesy decoration (not an accidental)."),
    Rule("S21", "fapvar std_one S21", "toolchain", "fix", r"\)-", "-)",
         "Write tie before closing slur."),
    Rule("S22", "fapvar std_one S22", "toolchain", "fix", r"(![^!\s]*\)!)\)", r")\1",
         "Write closing slur before closing decoration."),
    Rule("S24", "fapvar std_one S24", "toolchain", "fix", r"(![^!\s]*\)!)-", r"-\1",
         "Write tie before closing decoration."),
)


def violations(abc: str) -> dict[str, int]:
    doc = T.split(abc)
    return {r.id: sum(r.apply_body(doc.body(v))[1] for v in doc.voices) for r in RULES}


def repair(abc: str, rule_ids=None) -> tuple[str, list[dict]]:
    doc = T.split(abc)
    log = []
    # Fixed point handles nested closing slurs; hard limit guards pathological inputs.
    for _ in range(32):
        changed = False
        for v in doc.voices:
            for r in RULES:
                if rule_ids is not None and r.id not in rule_ids:
                    continue
                body, n = r.apply_body(doc.body(v))
                if n:
                    doc.set_body(v, body)
                    log.append({"rule": r.id, "voice": v, "n": n})
                    changed = True
        if not changed:
            return (T.serialize(doc) if log else abc), log
    raise ValueError("Repair fixed point not reached")


@dataclass(frozen=True)
class ScoreRule:
    id: str
    source: str
    layer: str
    kind: str
    description: str
    check: Callable
    repair: Callable


from omr_agent.rules.repairs import filler

R51=ScoreRule('R51','fapvar edit_rules R51 / std_one S17','structure','fix',
              'Single invisible-rest bar duration from agreeing peer voices; conservative subset.',
              filler.check,filler.repair)
REGISTRY={r.id:r for r in (*RULES,R51)}
