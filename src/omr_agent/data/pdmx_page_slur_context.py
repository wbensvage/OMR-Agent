"""Conservative source-ordinal slur boundary evidence; never synthesize endpoints."""
from fractions import Fraction
import copy
from omr_agent.data.pdmx import xml_root
def inspect_page_slur_context(xml,start_measure_index,end_measure_index,*,part_index=1):
    if any(type(v) is not int for v in (start_measure_index,end_measure_index,part_index)):
        raise TypeError("Source ordinals and part index must be integers")
    parts=xml_root(xml).findall("part")
    if not 1<=part_index<=len(parts):raise ValueError("Part index outside source")
    part=parts[part_index-1];measures=part.findall("measure")
    if not 1<=start_measure_index<=end_measure_index<=len(measures):raise ValueError("Invalid one-based source measure ordinal interval")
    active={};issues=[];events=[];edges=[];snapshots={1:[]};div=1
    def state():return copy.deepcopy([v for values in active.values() for v in values])
    def issue(kind,ref,**kw):issues.append(dict(kind=kind,event=ref,**kw))
    for ordinal,measure in enumerate(measures,1):
        snapshots[ordinal]=state();pos=last=Fraction(0);note_number=0
        for e in measure:
            if e.tag=="attributes":
                div=int(e.findtext("divisions",str(div)))
                if div<=0:raise ValueError("Nonpositive divisions")
            elif e.tag in ("backup","forward"):
                pos+=Fraction(int(e.findtext("duration","0")),div)*(-1 if e.tag=="backup" else 1)
            elif e.tag=="note":
                note_number+=1;chord=e.find("chord") is not None;grace=e.find("grace") is not None
                at=last if chord else pos;duration=Fraction(int(e.findtext("duration","0")),div)
                pitch=e.find("pitch");voice=e.findtext("voice","1");staff=e.findtext("staff","1")
                sound=([pitch.findtext("step"),pitch.findtext("alter","0"),pitch.findtext("octave")] if pitch is not None else None)
                base=dict(part_index=part_index,source_measure_index=ordinal,printed_measure_number=measure.get("number"),note_ordinal=note_number,onset=str(at),duration=str(duration),voice=voice,staff=staff,pitch=sound,grace=grace)
                marks=e.findall("notations/slur")
                for s in sorted(marks,key=lambda x:{"stop":0,"continue":1,"start":2}.get(x.get("type"),3)):
                    number=s.get("number","1");typ=s.get("type")
                    ref=dict(**base,number=number,number_was_explicit="number" in s.attrib,type=typ,raw_attributes=dict(s.attrib));events.append(ref)
                    if not number.isdigit() or int(number)<1:issue("unsupported_slur_number",ref)
                    if pitch is None:issue("slur_on_rest_or_unpitched_needs_review",ref)
                    key=(number,voice,staff);matches=active.get(key,[])
                    if typ=="start":
                        if matches:issue("overlapping_start_same_number_voice_staff",ref,open_starts=copy.deepcopy(matches))
                        active.setdefault(key,[]).append(dict(start=ref,continuations=[]))
                    elif typ in ("stop","continue"):
                        if len(matches)==1:
                            if typ=="continue":matches[0]["continuations"].append(ref)
                            else:
                                span=active.pop(key)[0];edges.append(dict(start=span["start"],continuations=span["continuations"],stop=ref))
                        elif len(matches)>1:
                            issue("ambiguous_stop_or_continue_multiple_open_starts",ref,open_starts=copy.deepcopy(matches))
                        else:
                            others=[v for k,values in active.items() if k[0]==number for v in values]
                            if others:issue("slur_voice_or_staff_transfer_not_automatically_matched",ref,other_identity_starts=copy.deepcopy(others))
                            issue("orphan_slur_"+typ,ref)
                    else:issue("unsupported_slur_type",ref)
                if not chord:
                    last=pos
                    if not grace:pos+=duration
        snapshots[ordinal+1]=state()
    incoming=snapshots[start_measure_index];outgoing=snapshots[end_measure_index+1]
    local_issues=[i for i in issues if start_measure_index<=i["event"]["source_measure_index"]<=end_measure_index]
    reasons=[]
    if len(parts)!=1:reasons.append("multipart_context_requires_separate_validation")
    if incoming:reasons.append("incoming_open_source_slurs")
    if outgoing:reasons.append("outgoing_open_source_slurs")
    if local_issues:reasons.append("slur_identity_or_endpoint_issues_within_page")
    return dict(source_part_count=len(parts),part_index=part_index,part_id=part.get("id"),source_start_measure_index=start_measure_index,source_end_measure_index=end_measure_index,printed_start_number=measures[start_measure_index-1].get("number"),printed_end_number=measures[end_measure_index-1].get("number"),
      incoming_open_slurs=incoming,outgoing_open_slurs=outgoing,issues_within_page=local_issues,all_source_issues=issues,source_final_open_slurs=state(),events_within_page=[e for e in events if start_measure_index<=e["source_measure_index"]<=end_measure_index],complete_source_edges=edges,
      status="held_source_slur_context" if reasons else "no_detected_slur_boundary_obstruction",reject_reasons=reasons,
      automatic_endpoint_edit_allowed=False,training_eligible=False,evaluation_eligible=False,
      limits=["One-based source measure ordinals, never printed measure labels, define boundaries","Exact part+number+voice+staff identity only; cross-voice/cross-staff same-number endpoints are held, not auto-matched","Repeated/slur-number collisions and orphan endpoints remain explicit","No repeat unfolding, implicit endpoint invention, source repair or complete notation/PDF correctness certificate","Only future batch preflight use under a newly frozen protocol; historical frozen decisions remain unchanged"])
