"""Read MusicXML (as produced by abc2xml) into simple, comparable structures.

NoteEvent keys follow fapvar's stage_check.notes_of convention (measure, onset in quarters, global staff,
step, alter, octave, grace) so results are comparable with the existing audit tooling; the clef is kept
separately because a clef error changes the *display* but not the sounding pitch.
"""
from __future__ import annotations

import collections
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from fractions import Fraction as Fr


@dataclass(frozen=True)
class NoteEvent:
    measure: int          # 1-based measure index within the file
    onset: Fr             # onset within the measure, quarter notes
    staff: int            # global staff number (top = 1)
    step: str
    alter: int
    octave: int
    grace: bool
    duration: Fr = Fr(0)
    ties: tuple[str, ...] = ()

    @property
    def midi(self) -> int:
        base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[self.step]
        return 12 * (self.octave + 1) + base + self.alter

    @property
    def diatonic(self) -> int:
        return 7 * self.octave + "CDEFGAB".index(self.step)


@dataclass
class ScoreView:
    notes: collections.Counter            # Counter[NoteEvent]
    clef_at: dict                         # NoteEvent -> clef string (sign+line+octave-change), first seen
    voice_bar_dur: dict                   # (part_first_staff, voice, measure) -> filled duration across staves
    bar_expected: dict                    # measure -> Fr expected duration from time signature (None if unknown)
    n_measures: int
    n_staves: int


def _int(el, tag, default="0"):
    t = el.findtext(tag)
    return int(t) if t not in (None, "") else int(default)


def parse(xml: str | bytes) -> ScoreView:
    root = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    notes: collections.Counter = collections.Counter()
    clef_at: dict = {}
    vdur: dict = collections.defaultdict(Fr)
    expected: dict = {}
    staff_offset = 0
    n_meas = 0
    for part in root.iter("part"):
        div = 1
        nst = 1
        clefs: dict = collections.defaultdict(list)   # staff -> [((mi,pos,order), clef)]
        raw = []
        order = 0
        cur_ts = None
        for mi, meas in enumerate(part.findall("measure")):
            n_meas = max(n_meas, mi + 1)
            pos = Fr(0)
            last = Fr(0)
            for el in meas:
                order += 1
                if el.tag == "attributes":
                    if el.find("divisions") is not None:
                        div = int(el.findtext("divisions"))
                    if el.findtext("staves"):
                        nst = max(nst, int(el.findtext("staves")))
                    t = el.find("time")
                    if t is not None and t.findtext("beats") and t.findtext("beat-type"):
                        try:
                            beats = sum(int(b) for b in t.findtext("beats").split("+"))
                            cur_ts = Fr(beats * 4, int(t.findtext("beat-type")))
                        except ValueError:
                            cur_ts = None
                    for c in el.findall("clef"):
                        oc = c.findtext("clef-octave-change") or "0"
                        clefs[int(c.get("number", "1"))].append(
                            ((mi, pos, order), c.findtext("sign", "") + c.findtext("line", "") + ("" if oc == "0" else oc)))
                elif el.tag == "backup":
                    pos -= Fr(_int(el, "duration"), div)
                elif el.tag == "forward":
                    d = Fr(_int(el, "duration"), div)
                    vkey = (staff_offset + 1, el.findtext("voice") or "1", mi + 1)
                    vdur[vkey] += d
                    pos += d
                elif el.tag == "note":
                    grace = el.find("grace") is not None
                    chord = el.find("chord") is not None
                    d = Fr(_int(el, "duration"), div)
                    on = last if chord else pos
                    st = _int(el, "staff", "1")
                    p = el.find("pitch")
                    if p is not None:
                        raw.append((mi, on, order, st, p.findtext("step"), int(float(p.findtext("alter") or 0)),
                                    int(p.findtext("octave")), grace, d,
                                    tuple(sorted(t.get("type", "") for t in el.findall("tie")))))
                    if not chord and not grace:
                        vkey = (staff_offset + 1, el.findtext("voice") or "1", mi + 1)
                        vdur[vkey] += d
                        last = pos
                        pos += d
            expected.setdefault(mi + 1, cur_ts)
        for mi, on, od, st, step, alt, octv, grace, duration, ties in raw:
            cur = "G2"
            for key, c in sorted(clefs[st]):
                if (key[0], key[1]) <= (mi, on):
                    cur = c
            ev = NoteEvent(mi + 1, on, staff_offset + st, step, alt, octv, grace, duration, ties)
            notes[ev] += 1
            clef_at.setdefault(ev, cur)
        staff_offset += nst
    return ScoreView(notes, clef_at, dict(vdur), expected, n_meas, staff_offset)
