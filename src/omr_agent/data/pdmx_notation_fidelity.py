"""Conservative meter/arpeggio fidelity diagnostics, never automatic source repairs."""
import argparse,json
from pathlib import Path
from collections import Counter
from fractions import Fraction
from omr_agent.data.pdmx import xml_root
def _encoded(x):return json.dumps(x,sort_keys=True,separators=(",",":"))
def notation_features(xml):
    arpeggio=Counter();meter=Counter();source_flags=[]
    for pi,part in enumerate(xml_root(xml).findall("part")):
        div=1
        for mi,measure in enumerate(part.findall("measure")):
            pos=last=Fraction(0)
            for e in measure:
                if e.tag=="attributes":
                    div=int(e.findtext("divisions",str(div)))
                    for t in e.findall("time"):
                        pairs=[(x.tag,(x.text or "").strip()) for x in t if x.tag in ("beats","beat-type")]
                        record=dict(part=pi,measure=mi,onset=str(pos),staff=t.get("number","all"),symbol=t.get("symbol"),pairs=pairs,senza_misura=t.find("senza-misura") is not None)
                        meter[_encoded(record)]+=1
                        expected={"cut":[("beats","2"),("beat-type","2")],"common":[("beats","4"),("beat-type","4")]}
                        if t.get("symbol") in expected and pairs!=expected[t.get("symbol")]:
                            source_flags.append(dict(kind="meter_symbol_numeric_ambiguity",event=record,decision="hold_do_not_rewrite_numeric_meter_from_symbol"))
                elif e.tag in ("backup","forward"):
                    pos+=Fraction(int(e.findtext("duration","0")),div)*(-1 if e.tag=="backup" else 1)
                elif e.tag=="note":
                    chord=e.find("chord") is not None;grace=e.find("grace") is not None
                    onset=last if chord else pos;duration=Fraction(int(e.findtext("duration","0")),div)
                    p=e.find("pitch")
                    pitch=([p.findtext("step"),str(Fraction(p.findtext("alter","0"))),p.findtext("octave")] if p is not None else ["unpitched_or_rest"])
                    for a in e.findall("notations/arpeggiate"):
                        arpeggio[_encoded(dict(part=pi,measure=mi,onset=str(onset),duration=str(duration),staff=e.findtext("staff","1"),voice=e.findtext("voice","1"),pitch=pitch,direction=a.get("direction"),unbroken=a.get("unbroken")))]+=1
                    if not chord:
                        last=pos
                        if not grace:pos+=duration
    return dict(arpeggio_attachments=arpeggio,meter_events=meter,source_flags=source_flags)
def compare_notation_fidelity(source,candidate):
    a,b=notation_features(source),notation_features(candidate);differences={}
    for key in ("arpeggio_attachments","meter_events"):
        missing=a[key]-b[key];added=b[key]-a[key]
        differences[key]=dict(equal=not missing and not added,removed=sum(missing.values()),added=sum(added.values()),removed_events=[dict(event=json.loads(k),count=v) for k,v in missing.items()],added_events=[dict(event=json.loads(k),count=v) for k,v in added.items()])
    held=bool(a["source_flags"] or b["source_flags"] or any(not x["equal"] for x in differences.values()))
    return dict(status="held_notation_or_source_ambiguity" if held else "declared_notation_features_preserved",features=differences,source_flags=a["source_flags"],candidate_flags=b["source_flags"],training_eligible=False,evaluation_eligible=False,limits=["Source/candidate voice numbering must be aligned by independent exact event evidence before comparison","Explicit up/down versus unspecified direction is not silently equated","Arpeggio per-note attachments and numeric time signatures are never silently collapsed","Only declared meter/arpeggio fields, not full MusicXML or source-PDF correctness","No source, converter, reader, ABC or global profile is modified"])
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("source",type=Path);p.add_argument("candidate",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError("Output exists")
    r=compare_notation_fidelity(a.source.read_bytes(),a.candidate.read_bytes())
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
