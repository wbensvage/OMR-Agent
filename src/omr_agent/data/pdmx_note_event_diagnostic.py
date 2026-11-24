"""Exact written-note multiset development distance; not OMR-NED or gold accuracy."""
import argparse,json,re
from collections import Counter
from fractions import Fraction
from pathlib import Path
import xml.etree.ElementTree as ET
KEY_FIELDS=("page_measure_ordinal","staff","quarter_onset","quarter_duration","step","integer_alter","octave")
class Held(ValueError):pass
def extract(xml,*,expected_staves):
    if type(expected_staves) is not int or expected_staves<1:raise Held("explicit_staff_contract_required")
    try:root=ET.fromstring(xml)
    except (ET.ParseError,TypeError,ValueError):raise Held("invalid_musicxml")
    if root.tag!="score-partwise":raise Held("unsupported_root_or_namespace")
    parts=root.findall("part")
    if len(parts)!=1:raise Held("single_part_required_no_automatic_part_mapping")
    if root.findall(".//transpose"):raise Held("transpose_not_supported")
    if root.findall(".//octave-shift"):raise Held("ottava_not_supported")
    if root.findall(".//unpitched"):raise Held("unpitched_not_supported")
    notes=Counter();voices=Counter();div=None;measure_count=0
    def duration(e):
        try:v=Fraction(e.findtext("duration","0"))
        except (ValueError,ZeroDivisionError):raise Held("invalid_duration")
        if v<0:raise Held("negative_duration")
        if div is None:raise Held("missing_explicit_divisions")
        return v/div
    for mi,measure in enumerate(parts[0].findall("measure"),1):
        measure_count=mi;pos=Fraction(0);last=None
        for e in measure:
            if e.tag=="attributes":
                value=e.findtext("divisions")
                if value is not None:
                    try:div=Fraction(value)
                    except (ValueError,ZeroDivisionError):raise Held("invalid_divisions")
                    if div<=0:raise Held("invalid_divisions")
                count=e.findtext("staves")
                if count is not None:
                    try:count=int(count)
                    except ValueError:raise Held("invalid_staff_count")
                    if count!=expected_staves:raise Held("declared_staff_count_differs_from_contract")
            elif e.tag in ("backup","forward"):
                d=duration(e);pos+=-d if e.tag=="backup" else d
                if pos<0:raise Held("negative_measure_cursor")
            elif e.tag=="note":
                chord=e.find("chord") is not None;grace=e.find("grace") is not None
                if chord and last is None:raise Held("chord_without_preceding_note")
                at=last if chord else pos
                d=duration(e) if e.find("duration") is not None else Fraction(0)
                if not grace and d<=0:raise Held("missing_or_zero_non_grace_duration")
                try:staff=int(e.findtext("staff","1"))
                except ValueError:raise Held("invalid_staff")
                if staff<1 or staff>expected_staves:raise Held("staff_outside_declared_contract")
                pitch=e.find("pitch")
                if pitch is not None:
                    step=pitch.findtext("step")
                    if step not in ("C","D","E","F","G","A","B"):raise Held("invalid_pitch_step")
                    try:alter=Fraction(pitch.findtext("alter","0"));octave=int(pitch.findtext("octave"))
                    except (ValueError,TypeError,ZeroDivisionError):raise Held("invalid_pitch")
                    if alter.denominator!=1:raise Held("microtone_not_supported")
                    key=(mi,staff,str(at),str(d),step,int(alter),octave);notes[key]+=1
                    voices[str(staff)+":"+e.findtext("voice","1")]+=1
                if not chord:
                    last=pos
                    if not grace:pos+=d
    if measure_count==0:raise Held("empty_part")
    return dict(notes=notes,voice_distribution=dict(voices),measures=measure_count,staves=expected_staves)
def diagnose(target_xml,prediction_xml,*,target_image_sha256,prediction_image_sha256,expected_staves):
    result=dict(metric="exact_written_note_event_distance_to_candidate_target_v1",key_fields=list(KEY_FIELDS),status="held",distance=None,
      image_binding=dict(target_sha256=target_image_sha256,prediction_sha256=prediction_image_sha256),training_eligible=False,evaluation_eligible=False,
      limits=["Candidate target is not independently certified gold","No automatic part/staff/voice relabelling, transposition, tempo rescaling or sequence alignment","Voice distribution only; no voice correctness metric","Rests/ties/slurs/clefs/directions/notation are not included in this note distance","Valid XML is not musical correctness"])
    if not all(isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) for v in (target_image_sha256,prediction_image_sha256)):
        result["reason"]="invalid_image_binding";return result
    if target_image_sha256!=prediction_image_sha256:result["reason"]="image_sha_mismatch";return result
    try:a=extract(target_xml,expected_staves=expected_staves)
    except Held as e:result["reason"]="target_"+str(e);return result
    result["target"]=dict(notes=sum(a["notes"].values()),measures=a["measures"],voice_distribution=a["voice_distribution"])
    if prediction_xml is None:result["reason"]="prediction_missing";return result
    try:b=extract(prediction_xml,expected_staves=expected_staves)
    except Held as e:result["reason"]="prediction_"+str(e);return result
    result["prediction"]=dict(notes=sum(b["notes"].values()),measures=b["measures"],voice_distribution=b["voice_distribution"])
    if a["measures"]!=b["measures"]:result["reason"]="measure_count_mismatch_no_automatic_time_alignment";return result
    total=sum(a["notes"].values())+sum(b["notes"].values())
    if total==0:result["reason"]="no_pitched_note_evidence";return result
    removed=a["notes"]-b["notes"];added=b["notes"]-a["notes"]
    count=sum(removed.values())+sum(added.values())
    result.update(status="measured_development_diagnostic",reason=None,distance=count/total,symmetric_difference_count=count,total_event_count=total,
      removed_examples=[dict(event=list(k),count=v) for k,v in list(removed.items())[:8]],
      added_examples=[dict(event=list(k),count=v) for k,v in list(added.items())[:8]])
    return result
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("--target",type=Path,required=True);p.add_argument("--prediction",type=Path)
    p.add_argument("--target-image-sha256",required=True);p.add_argument("--prediction-image-sha256",required=True);p.add_argument("--expected-staves",type=int,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise ValueError("Output exists")
    r=diagnose(a.target.read_bytes(),a.prediction.read_bytes() if a.prediction and a.prediction.is_file() else None,target_image_sha256=a.target_image_sha256,prediction_image_sha256=a.prediction_image_sha256,expected_staves=a.expected_staves)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(dict(status=r["status"],reason=r["reason"],distance=r["distance"])))
if __name__=="__main__":main()
