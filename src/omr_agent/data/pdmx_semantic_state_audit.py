"""Exact source-bound semantic-state diagnostics, not source-PDF or training clearance."""
from collections import defaultdict,Counter
from fractions import Fraction
import json
from omr_agent.data.pdmx import xml_root
STATE_FIELDS=("key_signature","key_mode_metadata","key_display","meter_signature","meter_display","clef_signature","clef_display","transpose")


class InvalidProvenanceMap(ValueError):
    """Structurally invalid mapping; not an XML or musical-difference exception."""

    def __init__(self, reason, field=None, row_index=None):
        self.reason = reason
        self.field = field
        self.row_index = row_index
        super().__init__(":".join(str(x) for x in (reason, field, row_index) if x is not None))


def validated_reader_maps(provenance, *, source=False):
    """Validate declared reader keys only; caller SHA/authority bindings stay external."""
    if type(source) is not bool:
        raise InvalidProvenanceMap("INVALID_SOURCE_ROLE")
    if source:
        if provenance is not None:
            raise InvalidProvenanceMap("SOURCE_ROLE_WITH_READER_PROVENANCE")
        return {}, {}
    if not isinstance(provenance, dict):
        raise InvalidProvenanceMap("PROVENANCE_NOT_DICT")

    def label(value, field, index):
        if isinstance(value, bool) or not (
                isinstance(value, int) or isinstance(value, str) and value.strip()):
            raise InvalidProvenanceMap("INVALID_MAPPING_LABEL", field, index)
        return str(value)

    maps = []
    for field, reader_key, source_key in (
        ("reader_to_source_staff", "staff", "source_staff"),
        ("reader_to_source_voice", "voice", "source_voice"),
    ):
        if field not in provenance:
            raise InvalidProvenanceMap("MISSING_MAPPING_FIELD", field)
        rows = provenance[field]
        if not isinstance(rows, list):
            raise InvalidProvenanceMap("MAPPING_NOT_LIST", field)
        mapping = {}
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise InvalidProvenanceMap("MAPPING_ROW_NOT_DICT", field, index)
            if any(key not in row for key in ("part", reader_key, source_key)):
                raise InvalidProvenanceMap("MISSING_MAPPING_ROW_KEY", field, index)
            part = row["part"]
            if not isinstance(part, str) or not part.strip():
                raise InvalidProvenanceMap("INVALID_MAPPING_PART", field, index)
            key = (part, label(row[reader_key], field, index))
            target = label(row[source_key], field, index)
            if key in mapping:
                raise InvalidProvenanceMap("DUPLICATE_READER_MAPPING_KEY", field, index)
            mapping[key] = target
        maps.append(mapping)
    return tuple(maps)


def _invalid_mapping_report(error):
    flag = dict(reason=error.reason, mapping_field=error.field, row_index=error.row_index)

    def unmeasured():
        return dict(equal=None, removed=None, added=None, removed_examples=[], added_examples=[])

    names = (*STATE_FIELDS, "other_attribute_coverage", "logical_staff_topology",
             "direction_semantic_events", "direction_spanner_connectivity", "rest_intervals")
    fields = {
        name: dict(**unmeasured(), status="NA", complete=False, equal_over_complete=None,
                   flags=[dict(flag)], coverage_flags=[dict(flag)])
        for name in names
    }
    for name in STATE_FIELDS:
        fields[name].update(missing_initial_or_carry_state=[], missing_state_count=None,
                            source_contexts=None, candidate_contexts=None,
                            redundant_same_state_declarations_collapsed=False)
    fields["other_attribute_coverage"].update(source_uncovered=[], candidate_uncovered=[])
    fields["direction_spanner_connectivity"]["reason"] = error.reason
    fields["rest_intervals"]["raw_rest_token_differences"] = unmeasured()
    return dict(
        schema="source-bound-semantic-active-state-v1", status="NA", complete=False,
        fields=fields, raw_source_declarations=[], raw_candidate_declarations=[],
        raw_source_directions=[], raw_candidate_directions=[],
        source_topology=[], candidate_topology=[],
        all_declared_components_complete_equal=False,
        mapping_validation=dict(status="INVALID", **flag, comparison_not_performed=True),
        limits=["Mapping structure was rejected; no XML fields or differences were measured",
                "Mapping validation does not establish caller SHA bindings or source-PDF authority"],
        training_eligible=False, evaluation_eligible=False,
    )

def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def raw(e):return [e.tag,dict(e.attrib),(e.text or "").strip(),[raw(c) for c in e]]
def semantic_direction_node(e):
 t=raw(e)
 layout={"default-x","default-y","relative-x","relative-y","font-family","font-size","font-style","font-weight","color","placement","id"}
 def strip(n):
  n[1]={k:v for k,v in n[1].items() if k not in layout}
  for c in n[3]:strip(c)
 strip(t);return t
def tick(mi,pos):return (mi,Fraction(pos))
def diff(a,b):
 removed=a-b;added=b-a
 return dict(equal=not removed and not added,removed=sum(removed.values()),added=sum(added.values()),removed_examples=[dict(value=json.loads(k),count=n) for k,n in list(removed.items())[:3]],added_examples=[dict(value=json.loads(k),count=n) for k,n in list(added.items())[:3]])
def union(xs):
 out=[]
 for a,b in sorted(xs):
  if out and a<=out[-1][1]:out[-1][1]=max(b,out[-1][1])
  else:out.append([a,b])
 return [[str(a),str(b)] for a,b in out]
def features(xml,*,provenance=None,source=False):
 sm,vm=validated_reader_maps(provenance,source=source)
 root=xml_root(xml);parts=root.findall("part");states={k:defaultdict(list) for k in STATE_FIELDS}
 flags=defaultdict(list);declarations=[];directions=[];rests=[];notes=[];grids=defaultdict(set);topology=[];uncovered_attributes=[];raw_directions=[];measure_counts=[]
 if source and len(parts)!=1:flags["all"].append(dict(reason="SOURCE_MULTIPART_UNSUPPORTED",parts=len(parts)))
 def fail(field,reason,**kw):flags[field].append(dict(reason=reason,**kw))
 def mapped_staff(pid,st):
  st=str(st)
  if source:return st
  if (pid,st) not in sm:raise ValueError("UNMAPPED_READER_STAFF:"+pid+":"+st)
  return sm[(pid,st)]
 def mapped_voice(pid,vo):
  if source:return str(vo)
  if (pid,str(vo)) not in vm:raise ValueError("UNMAPPED_OR_SYNTHETIC_READER_VOICE:"+pid+":"+str(vo))
  return vm[(pid,str(vo))]
 def add(field,st,where,value):states[field][st].append((where,value))
 def key_values(e):
  tags=[c.tag for c in e];allowed={"cancel","fifths","mode","key-step","key-alter","key-accidental","key-octave"}
  if any(t not in allowed for t in tags):raise ValueError("UNKNOWN_KEY_CHILD")
  fifths=e.findall("fifths")
  if len(fifths)==1:
   signature=["fifths",int(fifths[0].text)]
   if any(e.findall(t) for t in ("key-step","key-alter","key-accidental","key-octave")):raise ValueError("MIXED_KEY_FORMS")
  else:
   steps=e.findall("key-step");alters=e.findall("key-alter")
   if not steps or len(steps)!=len(alters):raise ValueError("UNSUPPORTED_NONTRADITIONAL_KEY")
   if any(s.text not in list("ABCDEFG") for s in steps):raise ValueError("BAD_KEY_STEP")
   signature=["nontraditional",[[s.text,str(Fraction(a.text))] for s,a in zip(steps,alters)],[(c.tag,dict(c.attrib),(c.text or "").strip()) for c in e if c.tag in ("key-accidental","key-octave")]]
  modes=e.findall("mode")
  if len(modes)>1:raise ValueError("MULTIPLE_KEY_MODES")
  mode=dict(specified=bool(modes),value=modes[0].text if modes else None)
  display=[{k:v for k,v in e.attrib.items() if k!="number"},[raw(c) for c in e if c.tag=="cancel"]]
  return signature,mode,display
 def time_values(e):
  if any(c.tag not in ("beats","beat-type","senza-misura") for c in e):raise ValueError("UNSUPPORTED_TIME_CHILD")
  free=e.findall("senza-misura")
  if free:
   if len(list(e))!=1:raise ValueError("MIXED_FREE_METER")
   signature=["senza-misura",free[0].text or ""]
  else:
   pairs=[];children=list(e)
   if len(children)%2:raise ValueError("UNPAIRED_METER_GROUP")
   for i in range(0,len(children),2):
    a,b=children[i:i+2]
    if a.tag!="beats" or b.tag!="beat-type":raise ValueError("METER_GROUP_ORDER")
    bs=(a.text or "").replace(" ","");bt=int(b.text)
    if bt<=0 or not bs or any(not n.isdigit() or int(n)<=0 for n in bs.split("+")):raise ValueError("INVALID_METER_NUMERIC")
    pairs.append([bs,str(bt)])
   if not pairs:raise ValueError("MISSING_METER_GROUPS")
   signature=pairs
  return signature,{k:v for k,v in e.attrib.items() if k!="number"}
 def clef_values(e):
  if any(c.tag not in ("sign","line","clef-octave-change") for c in e):raise ValueError("UNKNOWN_CLEF_CHILD")
  sign=e.findtext("sign")
  if sign not in ("G","F","C","percussion","TAB","jianpu","none"):raise ValueError("UNKNOWN_CLEF_SIGN")
  line=e.findtext("line")
  if sign in ("G","F","C") and line is None:raise ValueError("MISSING_REQUIRED_DECLARED_CLEF_LINE")
  return [sign,int(line) if line is not None else None,int(e.findtext("clef-octave-change","0"))],{k:v for k,v in e.attrib.items() if k!="number"}
 for pi,p in enumerate(parts):
  pid=p.get("id","");div=1;nstaff=1;seen_staves=None;measure_counts.append(len(p.findall("measure")))
  for mi,m in enumerate(p.findall("measure")):
   pos=last=Fraction(0)
   for e in m:
    if e.tag=="attributes":
     staves=e.find("staves")
     if staves is not None:
      n=int(staves.text)
      if n<=0:fail("topology","NONPOSITIVE_STAVES",part=pid,measure=mi);continue
      if (seen_staves is not None and n!=seen_staves) or (seen_staves is None and n!=1 and (mi>0 or pos!=0)):
       fail("topology","DYNAMIC_OR_LATE_INITIAL_STAVES_SCOPE",part=pid,measure=mi,onset=str(pos),before=nstaff,after=n)
       for field in STATE_FIELDS:fail(field,"DYNAMIC_SCOPE_UNSUPPORTED",part=pid,measure=mi)
      nstaff=n;seen_staves=n
     if e.find("divisions") is not None:
      div=int(e.findtext("divisions"))
      if div<=0:raise ValueError("NONPOSITIVE_DIVISIONS")
     try:common=[mapped_staff(pid,s) for s in range(1,nstaff+1)]
     except Exception as x:
      fail("all",repr(x),part=pid,measure=mi);common=[]
     topology.append(dict(part=pid,measure=mi,onset=str(pos),declared_staffs=nstaff,common_staffs=common))
     for st in common:grids[st].add(tick(mi,0))
     for node in e:
      declarations.append(dict(part=pid,measure=mi,onset=str(pos),raw=raw(node)))
      tag=node.tag
      if tag in ("divisions","staves"):continue
      if tag not in ("key","time","clef","transpose"):
       uncovered_attributes.append(dict(part=pid,measure=mi,onset=str(pos),raw=raw(node)));continue
      fields={"key":("key_signature","key_mode_metadata","key_display"),"time":("meter_signature","meter_display"),"clef":("clef_signature","clef_display"),"transpose":("transpose",)}[tag]
      try:
       number=node.get("number")
       localscope=[number] if number else (["1"] if tag=="clef" else [str(s) for s in range(1,nstaff+1)])
       if any(not str(s).isdigit() or not 1<=int(s)<=nstaff for s in localscope):raise ValueError("ATTRIBUTE_STAFF_OUTSIDE_DECLARATION")
       staffs=[mapped_staff(pid,s) for s in localscope]
       if tag=="key":values=key_values(node)
       elif tag=="time":values=time_values(node)
       elif tag=="clef":values=clef_values(node)
       else:
        if any(c.tag not in ("diatonic","chromatic","octave-change","double") for c in node):raise ValueError("UNKNOWN_TRANSPOSE_CHILD")
        values=([raw(c) for c in node],)
       for st in staffs:
        for field,value in zip(fields,values):add(field,st,tick(mi,pos),value)
      except Exception as x:
       for field in fields:fail(field,repr(x),part=pid,measure=mi,onset=str(pos),raw=raw(node))
    elif e.tag in ("backup","forward"):
     pos+=(-1 if e.tag=="backup" else 1)*Fraction(int(e.findtext("duration","0")),div)
    elif e.tag=="note":
     chord=e.find("chord") is not None;at=last if chord else pos;dur=Fraction(int(e.findtext("duration","0")),div);grace=e.find("grace") is not None
     try:
      local=e.findtext("staff","1")
      if not 1<=int(local)<=nstaff:raise ValueError("NOTE_STAFF_OUTSIDE_DECLARATION")
      st=mapped_staff(pid,local);grids[st].add(tick(mi,at));vo=mapped_voice(pid,e.findtext("voice","1"))
      rec=dict(staff=st,voice=vo,measure=mi,onset=str(at),duration=str(dur),hidden=e.get("print-object")=="no",raw=raw(e))
      if dur<0:raise ValueError("NEGATIVE_NOTE_DURATION")
      if e.find("rest") is not None:rests.append(rec)
      else:notes.append(rec)
     except Exception as x:fail("rest_intervals",repr(x),part=pid,measure=mi,onset=str(at),raw=raw(e))
     if not chord:
      last=pos
      if not grace:pos+=dur
    elif e.tag=="direction":
     raw_directions.append(dict(part=pid,measure=mi,onset=str(pos),raw=raw(e)))
     try:
      stnum=e.findtext("staff","1")
      if not 1<=int(stnum)<=nstaff:raise ValueError("DIRECTION_STAFF_OUTSIDE_DECLARATION")
      st=mapped_staff(pid,stnum);vo=mapped_voice(pid,e.findtext("voice")) if e.find("voice") is not None else None
      offset=Fraction(e.findtext("offset","0"))/div;at=pos+offset
      if at<0:raise ValueError("NEGATIVE_DIRECTION_POSITION_NOT_RELOCATED")
      extra=[c.tag for c in e if c.tag not in ("direction-type","offset","staff","voice","sound")]
      if extra:raise ValueError("UNSUPPORTED_DIRECTION_CHILD:"+",".join(extra))
      supported={"words","rehearsal","segno","coda","dynamics","wedge","pedal","octave-shift","metronome","bracket","dashes"}
      types=[n for t in e.findall("direction-type") for n in t]
      for node in types:
       if node.tag not in supported:raise ValueError("UNSUPPORTED_DIRECTION_TYPE:"+node.tag)
       if node.tag=="metronome" and any(c.tag not in ("beat-unit","beat-unit-dot","per-minute") for c in node):raise ValueError("UNSUPPORTED_METRONOME_STRUCTURE")
       if node.tag=="wedge" and node.get("type") not in ("crescendo","diminuendo","stop","continue"):raise ValueError("UNSUPPORTED_WEDGE_TYPE")
       if node.tag=="octave-shift" and node.get("type") not in ("up","down","stop","continue"):raise ValueError("UNSUPPORTED_OCTAVE_SHIFT_TYPE")
       if node.tag=="pedal" and node.get("type") not in ("start","stop","change","continue","discontinue","resume","sostenuto"):raise ValueError("UNSUPPORTED_PEDAL_TYPE")
       directions.append([mi,str(at),st,vo,node.tag,semantic_direction_node(node),dict(e.find("offset").attrib) if e.find("offset") is not None else {}])
      for sound in e.findall("sound"):
       if list(sound):raise ValueError("UNSUPPORTED_SOUND_CHILD")
       vals=dict(sound.attrib)
       if "tempo" in vals:vals["tempo"]=str(Fraction(vals["tempo"]))
       directions.append([mi,str(at),st,vo,"sound",vals,dict(e.find("offset").attrib) if e.find("offset") is not None else {}])
      if not types and not e.findall("sound"):raise ValueError("EMPTY_DIRECTION")
     except Exception as x:fail("direction_semantics",repr(x),part=pid,measure=mi,onset=str(pos),raw=raw(e))
  # Absent transpose is retained as implicit absence rather than invented numeric fields.
  try:
   for st in [mapped_staff(pid,s) for s in range(1,nstaff+1)]:
    if st not in states["transpose"]:states["transpose"][st].append((tick(0,0),["NO_TRANSPOSE_DECLARATION"]))
  except Exception as x:fail("transpose",repr(x),part=pid)
 # Detect logical rest/rest and rest/note overlaps across all staves; no voice reassignment.
 occupancy=defaultdict(list)
 for n in notes:
  if Fraction(n["duration"])>0:occupancy[(n["measure"],n["voice"])].append((Fraction(n["onset"]),Fraction(n["onset"])+Fraction(n["duration"])))
 for i,r in enumerate(rests):
  a=Fraction(r["onset"]);b=a+Fraction(r["duration"]);ctx=(r["measure"],r["voice"])
  if b>a and any(max(a,c)<min(b,d) for c,d in occupancy[ctx]):fail("rest_intervals","REST_OVERLAPS_NOTE_SAME_LOGICAL_VOICE",event=r)
 restgroups=defaultdict(list)
 for r in rests:restgroups[(r["measure"],r["voice"])].append(r)
 for ctx,rr in restgroups.items():
  xs=sorted((Fraction(r["onset"]),Fraction(r["onset"])+Fraction(r["duration"])) for r in rr if Fraction(r["duration"])>0)
  end=None
  for a,b in xs:
   if end is not None and a<end:fail("rest_intervals","REST_OVERLAP_SAME_LOGICAL_VOICE_CROSS_STAFF",context=list(ctx))
   end=max(end or b,b)
 return dict(states=states,flags=flags,raw_attribute_declarations=declarations,raw_directions=raw_directions,direction_events=directions,rests=rests,notes=notes,grids=grids,topology=topology,uncovered_attributes=uncovered_attributes,measure_counts=measure_counts)

def _state_report(a,b,field):
 flags=list(a["flags"].get("all",[]))+list(b["flags"].get("all",[]))+list(a["flags"].get(field,[]))+list(b["flags"].get(field,[]))
 if len(set(a["measure_counts"]+b["measure_counts"]))!=1:flags.append(dict(reason="MEASURE_COUNT_NOT_ONE_TO_ONE_NO_ALIGNMENT"))
 staffs=set(a["grids"])|set(b["grids"])|set(a["states"][field])|set(b["states"][field]);left=Counter();right=Counter();missing=[]
 def timeline(x,st):
  by=defaultdict(list)
  for t,v in x["states"][field].get(st,[]):by[t].append(v)
  out=[]
  for t,vs in sorted(by.items()):
   distinct={enc(v):v for v in vs}
   if len(distinct)>1:flags.append(dict(reason="CONFLICTING_SAME_TIME_DECLARATIONS",field=field,staff=st,measure=t[0],onset=str(t[1]),values=list(distinct.values())))
   else:out.append((t,next(iter(distinct.values()))))
  return out
 count=max(a["measure_counts"]+b["measure_counts"]+[0])
 for st in sorted(staffs):
  ta=timeline(a,st);tb=timeline(b,st)
  grid=set(a["grids"].get(st,set()))|set(b["grids"].get(st,set()))|{t for t,v in ta+tb}|{(i,Fraction(0)) for i in range(count)}
  ia=ib=0;va=vb=None
  for t in sorted(grid):
   while ia<len(ta) and ta[ia][0]<=t:va=ta[ia][1];ia+=1
   while ib<len(tb) and tb[ib][0]<=t:vb=tb[ib][1];ib+=1
   if va is None or vb is None:missing.append(dict(staff=st,measure=t[0],onset=str(t[1]),source_missing=va is None,candidate_missing=vb is None))
   left[enc([st,t[0],str(t[1]),va])]+=1;right[enc([st,t[0],str(t[1]),vb])]+=1
 report=diff(left,right);complete=not flags and not missing
 report.update(status="EQUAL" if complete and report["equal"] else "DIFF" if complete else "NA",complete=complete,equal_over_complete=report["equal"] if complete else None,coverage_flags=flags,missing_initial_or_carry_state=missing[:20],missing_state_count=len(missing),source_contexts=sum(left.values()),candidate_contexts=sum(right.values()),redundant_same_state_declarations_collapsed=True)
 return report
def _rest_report(a,b):
 flags=list(a["flags"].get("all",[]))+list(b["flags"].get("all",[]))+list(a["flags"].get("rest_intervals",[]))+list(b["flags"].get("rest_intervals",[]))
 def intervals(x):
  d=defaultdict(list);tokens=Counter()
  for r in x["rests"]:
   t=(r["measure"],r["staff"],r["voice"],r["hidden"]);start=Fraction(r["onset"]);end=start+Fraction(r["duration"])
   d[t].append((start,end));tokens[enc([*t,r["onset"],r["duration"],r["raw"]])]+=1
  return Counter({enc([*k,union(xs)]):1 for k,xs in d.items()}),tokens
 aa,at=intervals(a);bb,bt=intervals(b);r=diff(aa,bb);complete=not flags
 r.update(status="EQUAL" if complete and r["equal"] else "DIFF" if complete else "NA",complete=complete,equal_over_complete=r["equal"] if complete else None,flags=flags,raw_rest_token_differences=diff(at,bt),scope="exact visible/hidden interval union per measure/logicalvoice/staff, raw token changes separate; no padding autoacceptance")
 return r
def compare_semantic_state(source_xml,candidate_xml,provenance):
 try:
  validated_reader_maps(provenance)
  a=features(source_xml,source=True);b=features(candidate_xml,provenance=provenance)
 except InvalidProvenanceMap as error:
  return _invalid_mapping_report(error)
 fields={k:_state_report(a,b,k) for k in STATE_FIELDS}
 def event_report(counter_a,counter_b,flags):
  r=diff(counter_a,counter_b);complete=not flags
  r.update(status="EQUAL" if complete and r["equal"] else "DIFF" if complete else "NA",complete=complete,equal_over_complete=r["equal"] if complete else None,flags=flags);return r
 # Unknown non-key/meter attributes are isolated coverage, never silently removed to make a full pass.
 fields["other_attribute_coverage"]=dict(status="NA" if a["uncovered_attributes"] or b["uncovered_attributes"] else "EQUAL",complete=not a["uncovered_attributes"] and not b["uncovered_attributes"],equal_over_complete=True if not a["uncovered_attributes"] and not b["uncovered_attributes"] else None,source_uncovered=a["uncovered_attributes"],candidate_uncovered=b["uncovered_attributes"])
 ast=set(a["grids"]);bst=set(b["grids"])
 tf=list(a["flags"].get("all",[]))+list(b["flags"].get("all",[]))+list(a["flags"].get("topology",[]))+list(b["flags"].get("topology",[]))
 fields["logical_staff_topology"]=event_report(Counter({enc(sorted(ast)):1}),Counter({enc(sorted(bst)):1}),tf)
 fields["direction_semantic_events"]=event_report(Counter(enc(x) for x in a["direction_events"]),Counter(enc(x) for x in b["direction_events"]),list(a["flags"].get("all",[]))+list(b["flags"].get("all",[]))+list(a["flags"].get("direction_semantics",[]))+list(b["flags"].get("direction_semantics",[])))
 spanners={"wedge","pedal","octave-shift","bracket","dashes"}
 has_span=any(x[4] in spanners for x in a["direction_events"]+b["direction_events"])
 fields["direction_spanner_connectivity"]=dict(status="NA" if has_span else "EQUAL",complete=not has_span,equal_over_complete=True if not has_span else None,reason="Event parameters are compared, but no start/stop endpoint certification in this contract" if has_span else "No spanner events")
 fields["rest_intervals"]= _rest_report(a,b)
 return dict(schema="source-bound-semantic-active-state-v1",fields=fields,raw_source_declarations=a["raw_attribute_declarations"],raw_candidate_declarations=b["raw_attribute_declarations"],raw_source_directions=a["raw_directions"],raw_candidate_directions=b["raw_directions"],source_topology=a["topology"],candidate_topology=b["topology"],all_declared_components_complete_equal=all(x.get("complete") and x.get("equal_over_complete") is True for x in fields.values()),limits=["Mapping structure only; caller SHA/source bindings and source-PDF authority remain external","Same measure ordinal and exact Fraction positions, no alignment search or tolerance","Actual converter provenance only, not publisher identity or originalPDF visual proof","Key signature separate from mode metadata and print attributes; no invented major mode","Unknown attribute/type/scope and missing state retain NA; transpose absence retained explicitly","Directions preserve supported type events/offset/staff/voice/rawwords, event equality does not certify hairpin/pedal endpoints","Rest interval union is not equal raw symbols or automatic hidden-padding permission","Part metadata, complete notation/visual fidelity, rights, silver and training permission are outside this report"],training_eligible=False,evaluation_eligible=False)
