"""Notation connectivity diagnostics. Numeric label renaming is not endpoint loss."""
from fractions import Fraction
from collections import Counter,defaultdict
import json
from omr_agent.data.pdmx import xml_root
def encode(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def notation_graph(xml):
    root=xml_root(xml);edges=Counter();fingerings=Counter();arps=set();attachments=Counter();layout=Counter();issues=[]
    slurs={};ties={};occurrences=Counter()
    for pi,part in enumerate(root.findall("part")):
        divisions=1
        for mi,measure in enumerate(part.findall("measure")):
            pos=last=Fraction(0)
            for e in measure:
                if e.tag=="attributes":divisions=int(e.findtext("divisions",str(divisions)))
                elif e.tag in ("backup","forward"):
                    value=Fraction(int(e.findtext("duration","0")),divisions);pos+=-value if e.tag=="backup" else value
                elif e.tag=="note":
                    chord=e.find("chord") is not None;grace=e.find("grace") is not None
                    at=last if chord else pos;dur=Fraction(int(e.findtext("duration","0")),divisions)
                    voice=e.findtext("voice","1");staff=e.findtext("staff","1")
                    pitch=e.find("pitch")
                    sound=([pitch.findtext("step"),str(Fraction(pitch.findtext("alter","0"))),pitch.findtext("octave")] if pitch is not None else ["rest_or_unpitched"])
                    base=[pi,mi,str(at),str(dur),staff,voice,grace,sound]
                    token=encode(base);ordinal=occurrences[token];occurrences[token]+=1
                    ref=base+[ordinal]
                    for s in e.findall("notations/slur"):
                        typ=s.get("type");number=s.get("number","1");key=(pi,number)
                        attrs={k:v for k,v in s.attrib.items() if k not in ("number","type")}
                        if attrs:layout[encode(["slur",ref,typ,attrs])]+=1
                        if typ=="start":
                            if key in slurs:issues.append(dict(kind="overlapping_reused_slur_id",part=pi,number=number))
                            slurs[key]=[ref,[]]
                        elif typ=="continue":
                            if key not in slurs:issues.append(dict(kind="orphan_slur_continue",ref=ref))
                            else:slurs[key][1].append(ref)
                        elif typ=="stop":
                            if key not in slurs:issues.append(dict(kind="orphan_slur_stop",ref=ref))
                            else:
                                begin,middle=slurs.pop(key);edges[encode(["slur",begin,middle,ref])]+=1
                        else:issues.append(dict(kind="unsupported_slur_type",type=typ,ref=ref))
                    for role,path in (("playback_tie","tie"),("notation_tie","notations/tied")):
                        marks=e.findall(path);key=(role,pi,staff,voice,encode(sound))
                        for s in sorted(marks,key=lambda x:0 if x.get("type")=="stop" else 1):
                            typ=s.get("type")
                            attrs={k:v for k,v in s.attrib.items() if k not in ("number","type")}
                            if attrs:layout[encode([role,ref,typ,attrs])]+=1
                            if typ=="stop":
                                if key not in ties:issues.append(dict(kind="orphan_tie_stop",role=role,ref=ref))
                                else:edges[encode([role,ties.pop(key),ref])]+=1
                            elif typ=="start":
                                if key in ties:issues.append(dict(kind="overlapping_tie_start",role=role,ref=ref))
                                ties[key]=ref
                            else:issues.append(dict(kind="unsupported_tie_type",role=role,type=typ,ref=ref))
                    for f in e.findall("notations/technical/fingering"):
                        fingerings[encode([ref,f.text or ""])]+=1
                        if f.attrib:layout[encode(["fingering",ref,dict(f.attrib)])]+=1
                    for a in e.findall("notations/arpeggiate"):
                        group=[pi,mi,str(at),staff,voice,a.get("direction")]
                        arps.add(encode(group));attachments[encode([group,ref])]+=1
                        attrs={k:v for k,v in a.attrib.items() if k not in ("number","direction")}
                        if attrs:layout[encode(["arpeggiate",ref,attrs])]+=1
                    if not chord:
                        last=pos
                        if not grace:pos+=dur
    issues.extend(dict(kind="unclosed_slur",part=k[0],number=k[1],start=v[0]) for k,v in slurs.items())
    issues.extend(dict(kind="unclosed_tie",key=list(k),start=v) for k,v in ties.items())
    return dict(edges=edges,fingerings=fingerings,arpeggio_groups=Counter(arps),arpeggio_attachments=attachments,layout=layout,issues=issues)
def compare_notation_graphs(source,candidate):
    a,b=notation_graph(source),notation_graph(candidate);reports={}
    for key in ("edges","fingerings","arpeggio_groups","arpeggio_attachments","layout"):
        removed=a[key]-b[key];added=b[key]-a[key]
        reports[key]=dict(equal=not removed and not added,removed=sum(removed.values()),added=sum(added.values()),
            removed_examples=[dict(value=json.loads(k),count=v) for k,v in list(removed.items())[:4]],
            added_examples=[dict(value=json.loads(k),count=v) for k,v in list(added.items())[:4]])
    return dict(features=reports,source_issues=a["issues"],candidate_issues=b["issues"],
        all_edges_complete=not a["issues"] and not b["issues"],training_eligible=False,evaluation_eligible=False,
        limits=["Endpoint graph ignores numeric slur IDs only, not moved endpoints",
                "Cross-page orphan/unfinished notation is held, not automatically removed",
                "Layout attributes and arpeggio direction/attachments remain explicit differences",
                "This is diagnostic, not independent source-PDF or universal notation acceptance"])
