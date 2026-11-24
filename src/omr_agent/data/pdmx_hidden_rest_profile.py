"""Opt-in hidden-rest spelling contract, separate from the unchanged v5 gate."""
import json,copy,hashlib,argparse,re,xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict
from fractions import Fraction
from omr_agent.data.pdmx import xml_root
from omr_agent.data.pdmx_field_compare import compare
from omr_agent.data.pdmx_rest_intervals import interval_union
from omr_agent.abc.hidden_rest_spelling import propose_hidden_rest_spelling
from omr_agent.abc.tools import abc2xml
PROFILE="hidden-dyadic-rest-spelling-development-v2-hardening"
MUSIC_ERROR = re.compile(r"^(?:\*\*misplaced symbol:|syntax error\b|error:\s|error in (?:broken rhythm|M:)|illegal (?:duration|unit length)|could not relocate to staff:|conversion error:|\*\*illegal header field in body:|lyric extend error\b|exception\b)",re.I)
NON_MUSIC_INFO = re.compile(r"^(?:skipped header:|skipped I-field:|error in page format:)",re.I)
def classify_reader_messages(messages):
    result=dict(music_token_errors=[],non_music_information=[],unclassified_messages=[])
    for message in messages:
        line=message.strip()
        if line.startswith("-- "):line=line[3:]
        category="music_token_errors" if MUSIC_ERROR.search(line) else "non_music_information" if NON_MUSIC_INFO.search(line) else "unclassified_messages"
        result[category].append(message)
    return result

def projection_and_hidden(xml):
    root=xml_root(xml);hidden=defaultdict(list);logical_hidden=defaultdict(list);visible_occupancy=defaultdict(list);flags=[];count=0
    for pi,part in enumerate(root.findall("part")):
        div=1
        for mi,measure in enumerate(part.findall("measure")):
            pos=last=Fraction(0)
            for node in list(measure):
                if node.tag=="attributes":div=int(node.findtext("divisions",str(div)))
                elif node.tag in ("backup","forward"):pos+=Fraction(int(node.findtext("duration","0")),div)*(-1 if node.tag=="backup" else 1)
                elif node.tag=="note":
                    chord=node.find("chord") is not None;grace=node.find("grace") is not None
                    at=last if chord else pos;dur=Fraction(int(node.findtext("duration","0")),div)
                    voice=node.findtext("voice","1");staff=node.findtext("staff","1")
                    is_hidden=node.find("rest") is not None and node.get("print-object")=="no"
                    if is_hidden:
                        count+=1;hidden[(pi,staff,voice,mi)].append((str(at),str(at+dur)))
                        logical_hidden[(pi,voice,mi)].append((staff,str(at),str(at+dur)))
                        if chord or grace or dur<=0:flags.append("hidden_rest_chord_grace_or_nonpositive")
                        if set(node.attrib)-{"print-object"}:flags.append("unsupported_hidden_rest_attributes")
                        if any(c.tag not in {"rest","duration","voice","staff","type","dot"} for c in node):flags.append("unsupported_hidden_rest_notation_or_child")
                        rest=node.find("rest")
                        if list(rest) or set(rest.attrib)-{"measure"}:flags.append("unsupported_hidden_rest_display")
                        forward=ET.Element("forward");ET.SubElement(forward,"duration").text=node.findtext("duration","0")
                        index=list(measure).index(node);measure.remove(node);measure.insert(index,forward)
                    elif not grace and dur>0:visible_occupancy[(pi,voice,mi)].append((str(at),str(at+dur)))
                    if not chord:
                        last=pos
                        if not grace:pos+=dur
    unions={};overlaps=[]
    for key,events in hidden.items():
        merged,overlap=interval_union(events);unions[str(key)]=merged
        if overlap:overlaps.append(dict(context=list(key),kind="hidden_hidden_overlap"))
        pi,staff,voice,mi=key
        for a,b in events:
            for c,d in visible_occupancy.get((pi,voice,mi),[]):
                if max(Fraction(a),Fraction(c))<min(Fraction(b),Fraction(d)):
                    overlaps.append(dict(context=list(key),kind="hidden_visible_logical_voice_overlap",hidden=[a,b],visible=[c,d]))
    for context,events in logical_hidden.items():
        for index,(staff,a,b) in enumerate(events):
            for other_staff,c,d in events[index+1:]:
                if staff!=other_staff and max(Fraction(a),Fraction(c))<min(Fraction(b),Fraction(d)):
                    overlaps.append(dict(context=list(context),kind="hidden_hidden_logical_voice_cross_staff_overlap",staffs=[staff,other_staff],intervals=[[a,b],[c,d]]))
    return ET.tostring(root,encoding="unicode"),dict(unions=unions,flags=flags,overlaps=overlaps,token_count=count)
def validate_hidden_rest_contract(before_xml,after_xml):
    a,ha=projection_and_hidden(before_xml);b,hb=projection_and_hidden(after_xml);fields=compare(a,b)
    preserved=fields["all_compared_fields_equal"] and ha["unions"]==hb["unions"] and not ha["flags"] and not hb["flags"] and not ha["overlaps"] and not hb["overlaps"]
    return dict(ok=preserved,projected_nonhidden_music_fields=fields,hidden_interval_union_equal=ha["unions"]==hb["unions"],before_hidden=ha,after_hidden=hb,
      hidden_rest_token_count_changed=ha["token_count"]!=hb["token_count"],raw_nine_fields=compare(before_xml,after_xml),
      contract="Only hidden rest token/type/count may differ; exact timing union and all nonhidden music preserved",
      training_eligible=False,evaluation_eligible=False)
def apply_hidden_rest_profile(text):
    candidate,edits,scope=propose_hidden_rest_spelling(text)
    result=dict(profile=PROFILE,edits=edits,scope=scope,before_sha256=hashlib.sha256(text.encode()).hexdigest(),proposal_sha256=hashlib.sha256(candidate.encode()).hexdigest(),output_text=text,proposal_text=candidate,status="unchanged",readers={},training_eligible=False,evaluation_eligible=False)
    if not edits:
        if any(h.get("reason")=="unsupported_music_token" for h in scope.get("held_lines",[])):
            result["status"]="held_unsupported_music_syntax"
        return result
    keep=True
    for version in ("v238","v245"):
        a,b=abc2xml(text,version,preserve_merged_rests=True),abc2xml(candidate,version,preserve_merged_rests=True)
        r=dict(before_ok=a.ok,after_ok=b.ok,before_messages=a.messages,after_messages=b.messages,preserve_merged_rests=True)
        r["message_classification_before"]=classify_reader_messages(a.messages)
        r["message_classification_after"]=classify_reader_messages(b.messages)
        if a.ok and b.ok:
            r["contract"]=validate_hidden_rest_contract(a.output,b.output)
            no_music_errors=not r["message_classification_before"]["music_token_errors"] and not r["message_classification_after"]["music_token_errors"]
            keep=keep and r["contract"]["ok"] and no_music_errors
        else:keep=False
        result["readers"][version]=r
    result["status"]="explicit_hidden_rest_contract_checked_development" if keep else "held_hidden_rest_contract"
    if keep:result["output_text"]=candidate
    return result
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("source",type=Path);p.add_argument("output",type=Path);p.add_argument("--enable-hidden-rest-spelling",action="store_true");a=p.parse_args()
    if a.output.exists():raise ValueError("Output exists")
    text=a.source.read_bytes().decode("utf-8")
    r=apply_hidden_rest_profile(text) if a.enable_hidden_rest_spelling else dict(status="disabled",output_text=text,proposal_text=text,training_eligible=False,evaluation_eligible=False)
    a.output.mkdir(parents=True)
    for k,name in (("output_text","C2_candidate.abc"),("proposal_text","proposal.abc")):(a.output/name).write_bytes(r.pop(k).encode("utf-8"))
    (a.output/"result.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
