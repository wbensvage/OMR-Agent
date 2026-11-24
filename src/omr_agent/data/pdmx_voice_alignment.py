"""Exact pitched-event voice-label correspondence diagnostics only; never rewrite ABC."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from omr_agent.data.pdmx import xml_root

def voice_events(xml, *, include_rests=False):
    data=defaultdict(Counter);root=xml_root(xml)
    for pi,part in enumerate(root.findall("part")):
        divisions=1
        for mi,measure in enumerate(part.findall("measure")):
            pos=last=Fraction(0)
            for e in measure:
                if e.tag=="attributes":
                    divisions=int(e.findtext("divisions",str(divisions)))
                elif e.tag in ("backup","forward"):
                    dur=Fraction(int(e.findtext("duration","0")),divisions)
                    pos+=-dur if e.tag=="backup" else dur
                elif e.tag=="note":
                    chord=e.find("chord") is not None;grace=e.find("grace") is not None
                    at=last if chord else pos
                    dur=Fraction(int(e.findtext("duration","0")),divisions)
                    key=(pi,e.findtext("staff","1"),e.findtext("voice","1"))
                    events=data[key]
                    pitch=e.find("pitch");unpitched=e.find("unpitched");rest=e.find("rest")
                    if pitch is not None or unpitched is not None or (include_rests and rest is not None):
                        note=(["pitch",pitch.findtext("step"),str(Fraction(pitch.findtext("alter","0"))),pitch.findtext("octave")]
                              if pitch is not None else (["unpitched",unpitched.findtext("display-step"),unpitched.findtext("display-octave")] if unpitched is not None else ["rest"]))
                        token=json.dumps([pi,key[1],mi,str(at),str(dur),grace,note],separators=(",",":"))
                        events[token]+=1
                    if not chord:
                        last=pos
                        if not grace:pos+=dur
    return dict(data)

def compare_voice_labels(source,candidate, *, include_rests=False):
    a,b=voice_events(source,include_rests=include_rests),voice_events(candidate,include_rests=include_rests)
    pitched_a=Counter();pitched_b=Counter()
    for value in voice_events(source).values():pitched_a.update(value)
    for value in voice_events(candidate).values():pitched_b.update(value)
    total_a=Counter();total_b=Counter()
    for value in a.values():total_a.update(value)
    for value in b.values():total_b.update(value)
    result=dict(total_pitched_events_equal=pitched_a==pitched_b,total_event_evidence_equal=total_a==total_b,includes_rest_timing=include_rests,source_voice_contexts=len(a),candidate_voice_contexts=len(b),
                mapping=[],unresolved=[],training_eligible=False,evaluation_eligible=False,
                limits=["Pitched-event voice correspondence only, not rest/notation/source-PDF equivalence",
                        "No voice splitting, merging or event redistribution inferred",
                        "Part/staff indexing must already agree; no automatic staff reassignment"])
    if total_a!=total_b:
        result["status"]="held_pitched_event_difference" if pitched_a!=pitched_b else "held_rest_event_difference";return result
    if a==b:
        result["status"]="voice_labels_already_equal";return result
    def signature(counter):return tuple(sorted(counter.items()))
    ag=defaultdict(list);bg=defaultdict(list)
    for key,value in a.items():ag[signature(value)].append(key)
    for key,value in b.items():bg[signature(value)].append(key)
    assignments={}
    for sig,keys in ag.items():
        other=bg.get(sig,[])
        if not sig:
            result["unresolved"].append("empty_voice_requires_rest_or_other_evidence");continue
        if len(keys)!=1 or len(other)!=1:
            result["unresolved"].append("ambiguous_or_nonbijective_pitched_voice_signature");continue
        x,y=keys[0],other[0]
        if x[:2]!=y[:2]:
            result["unresolved"].append("part_or_staff_changed");continue
        assignments[x]=y
    if set(bg)!=set(ag):result["unresolved"].append("voice_split_merge_or_event_redistribution_not_label_renaming")
    cross={}
    for x,y in assignments.items():
        k=(x[0],x[2]);target=y[2]
        if k in cross and cross[k]!=target:result["unresolved"].append("inconsistent_cross_staff_voice_mapping")
        cross[k]=target
        result["mapping"].append(dict(part=x[0],staff=x[1],source_voice=x[2],candidate_voice=y[2]))
    result["status"]=("exact_voice_label_bijection_with_rest_timing" if include_rests else "exact_pitched_voice_label_bijection") if not result["unresolved"] and len(assignments)==len(a)==len(b) else "held_voice_identity_unresolved"
    return result
