"""Source tie diagnostics; no automatic tie deletion or tie-to-slur correction."""
from collections import defaultdict,Counter
from fractions import Fraction
from omr_agent.data.pdmx import xml_root
def inspect_ties(xml):
    root=xml_root(xml)
    repeats=bool(root.findall(".//repeat") or root.findall(".//ending"))
    voices=defaultdict(list)
    for pi,part in enumerate(root.findall("part")):
        div=1
        for mi,m in enumerate(part.findall("measure")):
            at=last=Fraction(0)
            for e in m:
                if e.tag=="attributes":div=int(e.findtext("divisions",str(div)))
                elif e.tag=="backup":at-=Fraction(int(e.findtext("duration","0")),div)
                elif e.tag=="forward":at+=Fraction(int(e.findtext("duration","0")),div)
                elif e.tag=="note":
                    chord=e.find("chord") is not None;grace=e.find("grace") is not None
                    position=last if chord else at;duration=Fraction(int(e.findtext("duration","0")),div)
                    p=e.find("pitch")
                    pitch=None if p is None else (p.findtext("step"),str(Fraction(p.findtext("alter","0"))),p.findtext("octave"))
                    kinds={x.get("type") for x in e.findall("tie")+e.findall("notations/tied")}
                    voices[(pi,e.findtext("voice","1"))].append(dict(measure=mi+1,onset=position,duration=duration,
                        pitch=pitch,kinds=kinds,staff=e.findtext("staff","1"),grace=grace))
                    if not chord:
                        last=at
                        if not grace:at+=duration
    findings=[];starts=0;matched=0
    for (part,voice),events in voices.items():
        groups=defaultdict(list)
        for e in events:
            if not e["grace"]:groups[(e["measure"],e["onset"])].append(e)
        keys=sorted(groups)
        for gi,key in enumerate(keys):
            for e in groups[key]:
                if "start" not in e["kinds"]:continue
                starts+=1;nextgroup=groups[keys[gi+1]] if gi+1<len(keys) else []
                target=next((n for n in nextgroup if n["pitch"] is not None and n["pitch"]==e["pitch"]),None)
                if target is not None and "stop" in target["kinds"]:
                    matched+=1;continue
                later=next((n for k in keys[gi+1:gi+17] for n in groups[k]
                            if n["pitch"]==e["pitch"] and n["pitch"] is not None and "stop" in n["kinds"]),None)
                reason="next_same_pitch_missing_stop" if target else "nonadjacent_same_pitch_stop" if later else "unresolved_tie_target"
                findings.append(dict(part_index=part,voice=voice,measure=e["measure"],onset=str(e["onset"]),pitch=e["pitch"],
                    staff=e["staff"],reason=reason,repeat_or_ending_context=repeats,
                    later_stop=None if later is None else dict(measure=later["measure"],onset=str(later["onset"]),staff=later["staff"]),
                    decision="independent_source_review_required"))
    grace_starts=sum("start" in e["kinds"] and e["grace"] for es in voices.values() for e in es)
    return dict(tie_starts=starts,next_same_pitch_with_stop=matched,grace_tie_starts_not_checked=grace_starts,
                findings=findings,repeat_or_ending_context=repeats,
                limits=["Sequential same-voice pitch/stop diagnosis only, not a complete tie validator",
                        "Repeats/endings, voice transfers and overlapping rhythms need separate interpretation",
                        "A nonadjacent stop may indicate mislabeled slur but is never auto-repaired",
                        "No PDF/source correctness acceptance inferred"])
