"""Field-level MusicXML differences, not a gold-certification or equivalence oracle."""
import json
from collections import Counter
from fractions import Fraction
from omr_agent.data.pdmx import xml_root

FIELDS=("pitched_events","per_note_voices","rests","ties_and_notation","directions","clefs","key_meter_attributes","barlines_harmony","part_metadata")
def tree(e):
    return [e.tag,dict(sorted(e.attrib.items())),(e.text or "").strip(),[tree(c) for c in e]]
def collect(xml):
    root=xml_root(xml);data={k:Counter() for k in FIELDS}
    def add(k,value):
        data[k][json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))]+=1
    for pi,part in enumerate(root.findall("part")):
        div=1
        for mi,measure in enumerate(part.findall("measure")):
            pos=last=Fraction(0)
            for e in measure:
                if e.tag=="attributes":
                    div=int(e.findtext("divisions",str(div)))
                    for c in e:
                        if c.tag=="divisions":continue
                        add("clefs" if c.tag=="clef" else "key_meter_attributes",[pi,mi,str(pos),tree(c)])
                elif e.tag in ("backup","forward"):
                    value=Fraction(int(e.findtext("duration","0")),div);pos+=-value if e.tag=="backup" else value
                elif e.tag=="note":
                    chord=e.find("chord") is not None;grace=e.find("grace") is not None
                    at=last if chord else pos;dur=Fraction(int(e.findtext("duration","0")),div)
                    staff=e.findtext("staff","1");voice=e.findtext("voice","1")
                    pitch=e.find("pitch");unpitched=e.find("unpitched");rest=e.find("rest")
                    base=[pi,mi,str(at),str(dur),staff,grace]
                    if pitch is not None:
                        sounding=[pitch.findtext("step"),str(Fraction(pitch.findtext("alter","0"))),pitch.findtext("octave")]
                        add("pitched_events",base+[sounding])
                        add("per_note_voices",base+[sounding,voice])
                    elif rest is not None:
                        add("rests",base+[voice,tree(rest),dict(e.attrib)])
                    elif unpitched is not None:
                        add("pitched_events",base+[tree(unpitched)])
                        add("per_note_voices",base+[tree(unpitched),voice])
                    omitted={"duration","chord","pitch","unpitched","rest","voice","staff"}
                    add("ties_and_notation",base+[voice,dict(e.attrib),[tree(c) for c in e if c.tag not in omitted]])
                    if not chord:
                        last=pos
                        if not grace:pos+=dur
                elif e.tag=="direction":add("directions",[pi,mi,str(pos),tree(e)])
                elif e.tag in ("barline","harmony"):add("barlines_harmony",[pi,mi,str(pos),tree(e)])
    for e in root.findall("part-list"):add("part_metadata",tree(e))
    return data
def compare(before,after,max_examples=4):
    a,b=collect(before),collect(after);report={}
    for k in FIELDS:
        removed=a[k]-b[k];added=b[k]-a[k]
        report[k]={"equal":not removed and not added,"removed":sum(removed.values()),"added":sum(added.values()),
           "removed_examples":[{"value":json.loads(s),"count":n} for s,n in list(removed.items())[:max_examples]],
           "added_examples":[{"value":json.loads(s),"count":n} for s,n in list(added.items())[:max_examples]]}
    return {"fields":report,"all_compared_fields_equal":all(r["equal"] for r in report.values()),
            "limits":["MusicXML reader outputs only, not independent PDF correctness",
                      "Listed field coverage is not exhaustive MusicXML semantics",
                      "Changed per-note voice identity is reported even when voice totals agree",
                      "Expected source-aware notation/metadata repairs still appear as differences"]}
