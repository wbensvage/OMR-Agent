"""Reference-free symbolic judge: toolchain acceptance + internal musical consistency.

Checks (each a count; see configs/judge/symbolic.yaml for weights):
  parse_fail      abc2xml v238 raised / produced nothing (whole candidate unusable)
  x238_msgs       abc2xml v238 warnings
  x245_msgs       abc2xml v245 warnings (NotaGen / Legato reader)
  m2ps_msgs       abcm2ps errors/warnings (layout-only hints excluded)
  bar_dur         voice-bars whose filled duration != time signature (first/last bar excluded: pickups)
  bar_count       voices whose bar count differs from the majority
  reader_disagree note events read differently by v238 and v245
  range           notes more than `range_steps` diatonic steps outside their clef's staff (octave errors)
score = sum_c w_c * count_c / max(1, n_bars)   (parse_fail contributes w * 1, not normalised)
"""
from __future__ import annotations

import collections
from fractions import Fraction as Fr

from omr_agent.abc import musicxml, text as T, tools
from omr_agent.judge.base import JudgeReport

# staff outer lines as diatonic numbers (7*octave + step index): bottom, top
_CLEF_LINES = {"G2": (30, 38), "F4": (18, 26), "C3": (24, 32), "C4": (22, 30), "C1": (28, 36)}

DEFAULT_WEIGHTS = {"parse_fail": 1.0, "x238_msgs": 1.0, "x245_msgs": 1.0, "m2ps_msgs": 1.0,
                   "bar_dur": 1.0, "bar_count": 1.0, "reader_disagree": 1.0, "range": 1.0}


def _clef_bounds(clef: str):
    base = clef[:2]
    oc = int(clef[2:]) if len(clef) > 2 else 0
    lo, hi = _CLEF_LINES.get(base, _CLEF_LINES["G2"])
    return lo + 7 * oc, hi + 7 * oc


class SymbolicJudge:
    name = "symbolic"

    def __init__(self, weights: dict | None = None, range_steps: int = 10, use_m2ps: bool = True):
        self.w = dict(DEFAULT_WEIGHTS, **(weights or {}))
        self.range_steps = range_steps
        self.use_m2ps = use_m2ps

    def judge(self, abc: str, image=None, state=None) -> JudgeReport:
        c: dict[str, float] = {k: 0.0 for k in self.w}
        det: dict[str, list[str]] = collections.defaultdict(list)
        r238 = tools.abc2xml(abc, "v238")
        r245 = tools.abc2xml(abc, "v245")
        c["x238_msgs"] = len(r238.messages)
        c["x245_msgs"] = len(r245.messages)
        det["x238_msgs"] = r238.messages[:5]
        det["x245_msgs"] = r245.messages[:5]
        if self.use_m2ps:
            rm = tools.abcm2ps(abc)
            c["m2ps_msgs"] = len(rm.messages)
            det["m2ps_msgs"] = rm.messages[:5]

        doc = T.split(abc)
        counts = [T.bar_count(doc.body(v)) for v in doc.voices]
        n_bars = max(counts) if counts else 0
        if counts:
            mode = collections.Counter(counts).most_common(1)[0][0]
            c["bar_count"] = sum(1 for x in counts if x != mode)

        view = None
        if not r238.ok:
            c["parse_fail"] = 1.0
        else:
            try:
                view = musicxml.parse(r238.output)
            except Exception as e:  # noqa: BLE001
                c["parse_fail"] = 1.0
                det["parse_fail"].append(repr(e))
        if view is not None:
            last = view.n_measures
            for (st, v, m), d in view.voice_bar_dur.items():
                exp = view.bar_expected.get(m)
                if exp is None or m in (1, last) or d == 0:
                    continue
                if d != exp:
                    c["bar_dur"] += 1
                    if len(det["bar_dur"]) < 5:
                        det["bar_dur"].append(f"m{m} part-start-staff{st} v{v}: {d} vs {exp}")
            for ev, n in view.notes.items():
                lo, hi = _clef_bounds(view.clef_at.get(ev, "G2"))
                if ev.diatonic < lo - self.range_steps or ev.diatonic > hi + self.range_steps:
                    c["range"] += n
            if r245.ok:
                try:
                    v245 = musicxml.parse(r245.output)
                    c["reader_disagree"] = sum(((view.notes - v245.notes) + (v245.notes - view.notes)).values())
                except Exception:  # noqa: BLE001
                    c["reader_disagree"] = 1.0
        nb = max(1, n_bars)
        score = sum(self.w[k] * (c[k] if k == "parse_fail" else c[k] / nb) for k in self.w)
        return JudgeReport(score=score, checks=c, details=dict(det),
                           artifacts={"view": view, "xml": r238.output if r238.ok else None, "n_bars": n_bars})
