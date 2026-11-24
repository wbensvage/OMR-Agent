"""Explicit read-only compatibility interpretation; never a default label rewrite."""
import re,xml.etree.ElementTree as ET
from fractions import Fraction
from collections import Counter
class Held(ValueError):pass
def score_contract(text):
 lines=text.splitlines();decl=[x for x in lines if re.match(r"^(?:%%(?:score|staves)|I:(?:score|staves))\b",x)]
 if len(decl)!=1:raise Held("one_static_score_declaration_required")
 m=re.fullmatch(r"(?:%%score|I:score)\s+\{\s*(.*?)\s*\}\s*",decl[0])
 if not m:raise Held("only_plain_single_brace_score_supported")
 halves=re.split(r"\s*\|\s*",m.group(1))
 if len(halves)!=2:raise Held("two_ordered_physical_staves_required")
 groups=[]
 for half in halves:
  half=half.strip()
  if half.startswith("("):
   if not half.endswith(")"):raise Held("invalid_voice_group")
   half=half[1:-1].strip()
  if not re.fullmatch(r"\d+(?:\s+\d+)*",half):raise Held("unsupported_score_tokens")
  groups.append(half.split())
 ids=[v for group in groups for v in group]
 if len(ids)!=len(set(ids)):raise Held("duplicate_voice_in_staff_groups")
 if re.search(r"(?:\[I:|\nI:|\n%%)\s*(?:score|staves|staff)\b",text.replace(decl[0],"",1)):raise Held("dynamic_staff_or_score_directive_unsupported")
 return groups
def quote_unique_primary_name(text):
 groups=score_contract(text);pattern=re.compile(r"(?m)^(V:(\d+)[^\r\n]*?)(?<!\S)(nm|name)=<\|text\|>(?=\s|$)")
 matches=list(pattern.finditer(text))
 if len(matches)!=1:raise Held("exactly_one_unquoted_primary_name_required")
 match=matches[0]
 if match.group(2)!=groups[0][0]:raise Held("primary_name_must_be_first_upper_staff_voice")
 headers=[x for x in text.splitlines() if re.match(r"^V:\d+\s+\S",x)]
 if sum(len(re.findall(r"(?<!\S)(?:nm|name)=",x)) for x in headers)!=1:raise Held("other_primary_names_present")
 if re.search(r"(?m)^(?:%%MIDI|I:MIDI)\b",text):raise Held("explicit_instrument_program_requires_separate_contract")
 start=match.end()-len("<|text|>");end=match.end()
 candidate=text[:start]+'"<|text|>"'+text[end:]
 # Precisely two added quote characters; every other original codepoint unchanged.
 if candidate[:start]!=text[:start] or candidate[start+1:end+1]!=text[start:end] or candidate[end+2:]!=text[end:]:raise Held("unexpected_rewrite")
 return dict(candidate=candidate,groups=groups,span=[start,end],original="<|text|>",quoted='"<|text|>"',scope="equivalent literal name attribute compatibility interpretation; not source instrument certification")
def _events(root,groups,adapted):
 parts=root.findall("part")
 if len(parts)!=(1 if adapted else 2):raise Held("unexpected_part_count")
 expected_ids=["P"+groups[0][0]] if adapted else ["P"+g[0] for g in groups]
 if [p.get("id") for p in parts]!=expected_ids:raise Held("part_ids_do_not_follow_declared_score_order")
 for forbidden in ("transpose","octave-shift","unpitched"):
  if root.findall(".//"+forbidden):raise Held("unsupported_"+forbidden)
 seq=[[m.get("number") for m in p.findall("measure")] for p in parts]
 if not seq[0] or any(s!=seq[0] for s in seq):raise Held("part_measure_sequence_not_identical")
 events=Counter();seen=set();extents={}
 upper=len(groups[0])
 for pi,part in enumerate(parts):
  division=None
  def duration(e):
   nonlocal division
   if division is None:raise Held("missing_divisions")
   value=Fraction(e.findtext("duration","0"))/division
   if value<0:raise Held("negative_duration")
   return value
  for mi,measure in enumerate(part.findall("measure"),1):
   cursor=Fraction(0);last=None;maxend=Fraction(0)
   for node in measure:
    if node.tag=="attributes":
     d=node.findtext("divisions")
     if d is not None:
      division=Fraction(d)
      if division<=0:raise Held("invalid_divisions")
     ns=node.findtext("staves")
     if ns is not None and int(ns)!=(2 if adapted else 1):raise Held("unexpected_declared_staves")
    elif node.tag in ("backup","forward"):
     cursor+=duration(node)*(-1 if node.tag=="backup" else 1)
     if cursor<0:raise Held("negative_cursor")
    elif node.tag=="note":
     chord=node.find("chord") is not None;grace=node.find("grace") is not None
     if chord and last is None:raise Held("orphan_chord")
     onset=last if chord else cursor;d=duration(node) if node.find("duration") is not None else Fraction(0)
     if not grace and d<=0:raise Held("zero_non_grace_duration")
     staff=int(node.findtext("staff","1"))
     voice=int(node.findtext("voice","1"))
     if adapted:
      if staff not in (1,2):raise Held("adapted_staff_outside_ordered_contract")
      local=voice-(upper if staff==2 else 0);physical=staff
     else:
      if staff!=1:raise Held("raw_part_contains_cross_staff_event")
      local=voice;physical=pi+1
     if local<1 or local>len(groups[physical-1]):raise Held("overlay_or_ambiguous_voice_number")
     source_voice=groups[physical-1][local-1];seen.add((physical,source_voice))
     pitch=node.find("pitch")
     if pitch is not None:
      alter=Fraction(pitch.findtext("alter","0"))
      if alter.denominator!=1:raise Held("microtone_unsupported")
      event=("pitch",pitch.findtext("step"),int(alter),int(pitch.findtext("octave")))
     elif node.find("rest") is not None:event=("rest",node.find("rest").get("measure","no"))
     else:raise Held("note_kind_unsupported")
     key=(mi,physical,source_voice,str(onset),str(d),event,grace,node.get("print-object","yes"))
     events[key]+=1;maxend=max(maxend,onset+d)
     if not chord:
      last=cursor
      if not grace:cursor+=d
   extents[(mi,0 if adapted else pi+1)]=str(maxend)
 expected={(i+1,v) for i,g in enumerate(groups) for v in g}
 if seen!=expected:raise Held("absent_voice_cannot_prove_unique_mapping")
 return events,seq[0],extents
def preservation(raw_xml,adapted_xml,groups):
 result=dict(status="held",representation_preserved=False,staff_mapping_source="literal ordered ABC score groups only; no prediction/pitch similarity",scope="compatibility interpretation, not source semantic certification")
 try:
  before=ET.fromstring(raw_xml);after=ET.fromstring(adapted_xml)
  if before.tag!="score-partwise" or after.tag!="score-partwise":raise Held("unsupported_root")
  a,an,ae=_events(before,groups,False);b,bn,be=_events(after,groups,True)
  result.update(before_events=sum(a.values()),after_events=sum(b.values()),raw_measure_count=len(an),adapted_measure_count=len(bn),difference_removed=sum((a-b).values()),difference_added=sum((b-a).values()))
  if an!=bn:raise Held("measure_sequence_changed")
  if a!=b:raise Held("exact_physical_staff_voice_fraction_event_difference")
  result.update(status="exact_event_representation_preserved",representation_preserved=True,event_key="measure ordinal, ordered physical staff, original ABC voice, Fraction onset/duration, written pitch or rest, grace, print-object",mapping=[dict(staff=i+1,source_ABC_voices=g,raw_part="P"+g[0],adapted_voice_offset=0 if i==0 else len(groups[0])) for i,g in enumerate(groups)])
 except Exception as e:result.update(reason=str(e),error_type=type(e).__name__)
 return result
