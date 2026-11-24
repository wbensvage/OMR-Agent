"""Supplementary context/group diagnostics; do not change a frozen batch gate."""
import json
from collections import Counter,defaultdict
from fractions import Fraction
from omr_agent.data.pdmx import xml_root
def enc(value):return json.dumps(value,sort_keys=True,separators=(",",":"))
def raw(e):return [e.tag,dict(e.attrib),(e.text or "").strip(),[raw(c) for c in e]]
def context_features(xml):
    contexts=Counter();groups=defaultdict(list);flags=[];declarations=[];raw_arpeggios=[]
    for pi,part in enumerate(xml_root(xml).findall("part")):
        keys={};meters={};div=1
        for mi,measure in enumerate(part.findall("measure")):
            pos=last=Fraction(0)
            for e in measure:
                if e.tag=="attributes":
                    div=int(e.findtext("divisions",str(div)))
                    for tag,target in (("key",keys),("time",meters)):
                        for node in e.findall(tag):
                            target[node.get("number","all")]=raw(node)
                            declarations.append(dict(part=pi,measure=mi,onset=str(pos),kind=tag,raw=raw(node)))
                elif e.tag in ("backup","forward"):
                    pos+=Fraction(int(e.findtext("duration","0")),div)*(-1 if e.tag=="backup" else 1)
                elif e.tag=="note":
                    chord=e.find("chord") is not None;grace=e.find("grace") is not None
                    at=last if chord else pos;dur=Fraction(int(e.findtext("duration","0")),div)
                    staff=e.findtext("staff","1");voice=e.findtext("voice","1")
                    pitch=e.find("pitch")
                    sound=([pitch.findtext("step"),str(Fraction(pitch.findtext("alter","0"))),pitch.findtext("octave")] if pitch is not None else ["rest_or_unpitched"])
                    ref=dict(part=pi,measure=mi,onset=str(at),duration=str(dur),staff=staff,voice=voice,pitch=sound,grace=grace)
                    key=keys.get(staff,keys.get("all"));meter=meters.get(staff,meters.get("all"))
                    contexts[enc(dict(ref=ref,effective_key=key,effective_meter=meter))]+=1
                    for kind,node in (("key",key),("meter",meter)):
                        if node is None:flags.append(dict(kind="unresolved_inherited_"+kind,ref=ref))
                    for a in e.findall("notations/arpeggiate"):
                        number=a.get("number","1");g=(pi,mi,str(at),number)
                        member=dict(ref=ref,direction=a.get("direction"),unbroken=a.get("unbroken"))
                        groups[g].append(member)
                        raw_arpeggios.append(dict(group_number=number,ref=ref,raw=raw(a)))
                    if not chord:
                        last=pos
                        if not grace:pos+=dur
    semantic_groups=Counter()
    for (pi,mi,at,number),members in groups.items():
        members=sorted(members,key=enc);semantic_groups[enc(dict(part=pi,measure=mi,onset=at,members=members))]+=1
        staffs={m["ref"]["staff"] for m in members};voices={m["ref"]["voice"] for m in members}
        if len(staffs)>1:flags.append(dict(kind="cross_staff_arpeggio_group_requires_qualified_validation",part=pi,measure=mi,onset=at,group_number=number,staffs=sorted(staffs)))
        if len(voices)>1:flags.append(dict(kind="multi_voice_arpeggio_group_requires_qualified_validation",part=pi,measure=mi,onset=at,group_number=number,voices=sorted(voices)))
    return dict(effective_note_contexts=contexts,arpeggio_group_membership=semantic_groups,raw_declarations=declarations,raw_arpeggios=raw_arpeggios,context_or_group_flags=flags)
def compare_notation_context(source,candidate):
    a,b=context_features(source),context_features(candidate);features={}
    for name in ("effective_note_contexts","arpeggio_group_membership"):
        removed=a[name]-b[name];added=b[name]-a[name]
        features[name]=dict(equal=not removed and not added,removed=sum(removed.values()),added=sum(added.values()),removed_examples=[dict(value=json.loads(k),count=v) for k,v in list(removed.items())[:6]],added_examples=[dict(value=json.loads(k),count=v) for k,v in list(added.items())[:6]])
    return dict(supplementary_only=True,features=features,source_declarations=a["raw_declarations"],candidate_declarations=b["raw_declarations"],source_raw_arpeggios=a["raw_arpeggios"],candidate_raw_arpeggios=b["raw_arpeggios"],source_flags=a["context_or_group_flags"],candidate_flags=b["context_or_group_flags"],apply_to_existing_frozen_batch=False,training_eligible=False,evaluation_eligible=False,limits=["No defaults invented for absent key/meter; inherited state is tracked per part/staff","Numeric arpeggio IDs may be renamed only when entire endpoint grouping stays same; raw IDs remain recorded","Cross-staff/multi-voice arpeggio groups require separate qualified validation","All raw key/time/arpeggio attributes retained; context differences are not automatically errors","This post-hoc diagnostic does not tune rules, thresholds, frozen selections or acceptance"])
