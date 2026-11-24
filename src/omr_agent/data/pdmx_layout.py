"""MusicXML page-boundary evidence, not PDF/music correspondence certification."""
from omr_agent.data.pdmx import xml_root
def source_page_ranges(xml):
    root=xml_root(xml);parts=[];flags=[]
    for pi,part in enumerate(root.findall("part"),1):
        measures=part.findall("measure")
        if not measures:
            flags.append("empty_part:"+str(pi));parts.append(dict(part_id=part.get("id"),pages=[]));continue
        starts=[1]
        for index,measure in enumerate(measures,1):
            if any(p.get("new-page")=="yes" for p in measure.findall("print")):
                if index==1:flags.append("initial_new_page_ambiguous:"+str(pi))
                elif starts[-1]!=index:starts.append(index)
        pages=[]
        for page,start in enumerate(starts,1):
            end=starts[page]-1 if page<len(starts) else len(measures)
            pages.append(dict(page=page,start_measure_index=start,end_measure_index=end,
                printed_start_number=measures[start-1].get("number"),
                printed_end_number=measures[end-1].get("number")))
        parts.append(dict(part_id=part.get("id"),measure_count=len(measures),pages=pages))
    if not parts:raise ValueError("No MusicXML parts")
    return dict(parts=parts,flags=flags,measure_identity="one-based source ordinal, printed number retained separately",source_pdf_correspondence_accepted=False)

def boundary_contexts(xml):
    """Diagnostic inherited state. Never silently inject/correct page labels.
    Tie keys are source voice+written pitch, allowing cross-staff continuations.
    Direction offsets, repeats/endings and voice transfers remain limitations.
    """
    import xml.etree.ElementTree as ET
    root=xml_root(xml);layout=source_page_ranges(xml);reports=[]
    for part_index,(part,part_layout) in enumerate(zip(root.findall("part"),layout["parts"]),1):
        starts={p["start_measure_index"]:p["page"] for p in part_layout["pages"] if p["page"]>1}
        attrs={};ties={};directions={};offsets=False
        repeated=bool(part.findall(".//repeat") or part.findall(".//ending"))
        for index,measure in enumerate(part.findall("measure"),1):
            if index in starts:
                flags=[]
                if ties:flags.append("open_source_ties")
                flags.extend(sorted({"open_"+key[0] for key in directions}))
                if offsets:flags.append("direction_offsets_need_timing_interpretation")
                reports.append(dict(part_index=part_index,part_id=part.get("id"),page=starts[index],source_measure_index=index,printed_number=measure.get("number"),
                    inherited_attributes=dict(attrs),open_ties=list(ties.values()),
                    open_directions=list(directions.values()),flags=flags,repeat_or_ending_context=repeated,
                    automatic_page_label_acceptance=False))
            for e in measure:
                if e.tag=="attributes":
                    for item in e:
                        key=item.tag+":"+item.get("number","1")
                        attrs[key]=ET.tostring(item,encoding="unicode")
                elif e.tag=="note" and e.find("pitch") is not None:
                    voice=e.findtext("voice","1");p=e.find("pitch")
                    pitch=(p.findtext("step"),p.findtext("alter","0"),p.findtext("octave"))
                    key=(voice,pitch)
                    types={t.get("type") for t in e.findall("tie")+e.findall("notations/tied")}
                    if "stop" in types:ties.pop(key,None)
                    if "start" in types:ties[key]=dict(voice=voice,staff=e.findtext("staff","1"),pitch=list(pitch),source_start_measure_index=index)
                elif e.tag=="direction":
                    offsets=offsets or e.findtext("offset","0") not in ("","0")
                    for dtype in e.findall("direction-type"):
                        for item in dtype:
                            if item.tag not in ("wedge","pedal","octave-shift"):continue
                            key=(item.tag,item.get("number","1"),e.findtext("staff","1"),e.findtext("voice","1"))
                            kind=item.get("type")
                            if kind in ("stop","discontinue"):directions.pop(key,None)
                            elif kind in ("start","resume","crescendo","diminuendo","up","down"):
                                directions[key]=dict(kind=item.tag,type=kind,number=key[1],staff=key[2],voice=key[3],source_start_measure_index=index,xml=ET.tostring(item,encoding="unicode"))
    return dict(boundaries=reports,limits=["Source voice/written-pitch tie state only, not sounding-pitch or repeat-unfolded validation",
        "Overlapping same-pitch ties, voice transfers and timed direction offsets need separate interpretation",
        "Inherited XML context is evidence, not an automatically accepted sliced ABC label"])
