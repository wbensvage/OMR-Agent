"""Ground-truth error metrics (need the gold) and the statistics used to validate the judge.

note_error: symmetric-difference rate over note events keyed by (measure, onset, staff, pitch, grace),
            i.e. an OMR-NED-style (I + D) / (N_pred + N_gold) restricted to pitched notes. It is cheap and
            exact; musicdiff OMR-NED is computed additionally where configured (see omr_ned()).
"""
from __future__ import annotations

import collections
import math
import random
from typing import Iterable, Sequence

from omr_agent.abc.musicxml import ScoreView


def note_error(pred: ScoreView | None, gold: ScoreView, ignore_staff: bool = False) -> float:
    if pred is None:
        return 1.0

    def key(c: collections.Counter) -> collections.Counter:
        if not ignore_staff:
            return c
        out: collections.Counter = collections.Counter()
        for ev, n in c.items():
            out[(ev.measure, ev.onset, ev.step, ev.alter, ev.octave, ev.grace, ev.duration, ev.ties)] += n
        return out

    a, b = key(pred.notes), key(gold.notes)
    diff = sum(((a - b) + (b - a)).values())
    tot = sum(a.values()) + sum(b.values())
    return diff / tot if tot else 0.0


def omr_ned(pred_xml: str | None, gold_xml: str) -> float | None:
    """musicdiff OMR-NED (community metric). Returns None if musicdiff fails on this pair."""
    if pred_xml is None:
        return 1.0
    try:
        import tempfile, os, csv
        import musicdiff
        from musicdiff import DetailLevel
        with tempfile.TemporaryDirectory() as td:
            pred, gold, out = (os.path.join(td,n) for n in ('pred','gold','metrics'))
            os.makedirs(pred); os.makedirs(gold); os.makedirs(out)
            for folder, xml in ((pred,pred_xml),(gold,gold_xml)):
                with open(os.path.join(folder,'score.musicxml'),'w',encoding='utf8') as f:
                    f.write(xml)
            r, output = musicdiff.diff_ml_training(pred, gold, out, detail=DetailLevel.AllObjects)
            with open(output,encoding='utf8') as f:
                records = list(csv.reader(f,skipinitialspace=True))
            # The library can skip an unreadable pair and still return aggregate 0.
            # Never misreport that case as a perfect transcription.
            if not any(len(row)>2 and row[1].endswith('score.musicxml')
                       and row[2].endswith('score.musicxml') for row in records):
                return None
        return float(r)
    except Exception:  # noqa: BLE001
        return None


# --- statistics -------------------------------------------------------------------------------------
def _rank(x: Sequence[float]) -> list[float]:
    order = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    rx, ry = _rank(x), _rank(y)
    n = len(x)
    if not n:
        return float("nan")
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    vy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return cov / (vx * vy) if vx and vy else float("nan")


def auroc(scores: Sequence[float], labels: Sequence[int]) -> float:
    """P(score_pos > score_neg) with ties counted 1/2."""
    pos = [s for s, l in zip(scores, labels) if l]
    neg = [s for s, l in zip(scores, labels) if not l]
    if not pos or not neg:
        return float("nan")
    r = _rank(list(pos) + list(neg))
    rp = sum(r[: len(pos)])
    return (rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def bootstrap_ci(groups: Iterable, stat, n: int = 1000, seed: int = 0, alpha: float = 0.05):
    """Cluster bootstrap: resample groups (e.g. works) with replacement; stat(list_of_groups) -> float."""
    groups = list(groups)
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        sample = [groups[rng.randrange(len(groups))] for _ in groups]
        v = stat(sample)
        if v == v:  # not NaN
            vals.append(v)
    vals.sort()
    if not vals:
        return (float("nan"), float("nan"))
    return (vals[int(alpha / 2 * len(vals))], vals[min(len(vals) - 1, int((1 - alpha / 2) * len(vals)))])
