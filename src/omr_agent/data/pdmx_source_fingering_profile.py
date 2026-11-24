"""Explicit source-assisted fingering export profile; stock/default labels are untouched."""
from pathlib import Path
from fractions import Fraction
import sys,json,hashlib,subprocess,zipfile
from omr_agent.config import REPO_ROOT,load_yaml
from omr_agent.data.pdmx import xml_root
OLD=b"            if not isTab: note.before += ['!%s!' % finger.text] # fingering goes before chord (addChord)"
NEW=br"""            if not isTab:
                _raw_finger_text = finger.text or ''
                _finger_tokens = _raw_finger_text.split()
                if _finger_tokens and all(_f in ('0','1','2','3','4','5') for _f in _finger_tokens):
                    note.ntdec += ''.join('!%s!' % _f for _f in _finger_tokens)
                elif _raw_finger_text and not _raw_finger_text.strip():
                    pass # Whitespace-only text retained exactly in source-bound ABC provenance comments, typed fingering remains NA.
                else:
                    raise ValueError('Unsupported fingering text; source-assisted profile refuses guessing')"""
def digest(b):return hashlib.sha256(b).hexdigest()
def derive_profile(stock):
 if stock.count(OLD)!=1:raise ValueError("Stock fingering context not unique")
 return stock.replace(OLD,NEW,1)
def preflight(xml):
 root=xml_root(xml);records=[]
 if any(e.text=="TAB" for e in root.findall(".//clef/sign")):raise ValueError("TAB outside this profile")
 for pi,p in enumerate(root.findall("part")):
  div=1
  for mi,m in enumerate(p.findall("measure")):
   at=last=Fraction(0)
   for ni,n in enumerate(m):
    if n.tag=="attributes":div=int(n.findtext("divisions",str(div)))
    elif n.tag in ("backup","forward"):at+=(-1 if n.tag=="backup" else 1)*Fraction(int(n.findtext("duration","0")),div)
    elif n.tag=="note":
     pos=last if n.find("chord") is not None else at;dur=Fraction(int(n.findtext("duration","0")),div)
     for finger in n.findall("notations/technical/fingering"):
      raw=finger.text or "";tokens=raw.split()
      if any(k in finger.attrib for k in ("substitution","alternate")):raise ValueError("Substitution/alternate semantics unsupported")
      if tokens:
       if any(t not in ("0","1","2","3","4","5") for t in tokens):raise ValueError("Unsupported fingering text; never concatenate or discard")
       action="PER_NOTE_ORDERED_DIGIT_DECORATIONS";typed="DIGIT_SEQUENCE_AND_NOTE_ANCHOR_SUPPORTED"
      elif raw and all(c in " \t\r\n" for c in raw):
       if n.find("chord") is not None:raise ValueError("Whitespace text fallback cannot preserve nonfirst chord-member anchor")
       action="WHITESPACE_ONLY_AS_EXACT_NONPRINTING_PROVENANCE";typed="NA_TYPED_FINGERING_WHITESPACE_ONLY"
      else:raise ValueError("Empty/unknown fingering unsupported")
      pitch=n.find("pitch")
      records.append(dict(part_ordinal=pi,part_id=p.get("id"),measure_ordinal=mi,printed_measure=m.get("number"),XML_child_ordinal=ni,onset=str(pos),duration=str(dur),voice=n.findtext("voice","1"),staff=n.findtext("staff","1"),pitch=[pitch.findtext("step"),pitch.findtext("alter","0"),pitch.findtext("octave")] if pitch is not None else None,chord_member=n.find("chord") is not None,raw_fingering_text=raw,raw_fingering_attributes=dict(finger.attrib),ordered_digit_tokens=tokens,action=action,typed_semantic_coverage=typed,layout_and_placement_NOT_certified=True))
     if n.find("chord") is None:
      last=at
      if n.find("grace") is None:at+=dur
 return records
def convert_source_fingerings(source,output,*,enable_source_assisted_fingerings=False):
 if enable_source_assisted_fingerings is not True:raise PermissionError("Explicit source-assisted fingering profile opt-in required")
 source=Path(source).resolve();output=Path(output).resolve()
 if output.exists():raise ValueError("Use a new output directory")
 raw=source.read_bytes()
 if source.suffix.lower()==".mxl":
  with zipfile.ZipFile(source) as z:
   members=[n for n in z.namelist() if n[:4]!="META" and n.lower().endswith((".xml",".musicxml"))]
   if not members:raise ValueError("MXL member absent")
   xml=z.read(members[0]);member=members[0]
 else:xml=raw;member=None
 ledger=preflight(xml);cfg=load_yaml(REPO_ROOT/"configs/pdmx.yaml");stock=(REPO_ROOT/cfg["stock_converter"]).resolve();code=stock.read_bytes();derived=derive_profile(code);output.mkdir(parents=True,exist_ok=False)
 engine=output/"profile_converter.py";engine.write_bytes(derived);(output/"SOURCE_FINGERING_LEDGER.json").write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding="utf-8")
 (output/"source_member.xml").write_bytes(xml)
 flags=[*cfg["converter_flags"],"--wev"]
 cp=subprocess.run([sys.executable,"-I","-X","utf8",str(engine),*flags,str(source)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
 (output/"conversion.stdout.raw").write_bytes(cp.stdout.encode("utf-8"));(output/"conversion.stderr.log").write_bytes(cp.stderr.encode("utf-8"))
 blank_comments="".join("% source-fingering-whitespace-provenance "+json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n" for r in ledger if r["typed_semantic_coverage"].startswith("NA"))
 if cp.stdout:(output/"source_assisted_fingerings.abc").write_bytes((blank_comments+cp.stdout).encode("utf-8"))
 if stock.read_bytes()!=code:raise RuntimeError("Stock changed during conversion")
 result=dict(profile="source-assisted-per-note-fingering-export-v2-nonprinting-blank",source_path=str(source),source_sha256=digest(raw),source_member=member,source_member_sha256=digest(xml),stock_path=str(stock),stock_sha256=digest(code),derived_converter_sha256=digest(derived),flags=flags,returncode=cp.returncode,ledger_entries=len(ledger),ordered_digit_tokens=sum(len(r["ordered_digit_tokens"]) for r in ledger),typed_fingering_NA_items=sum(r["typed_semantic_coverage"].startswith("NA") for r in ledger),old_vendor_unchanged=True,default_not_enabled=True,training_eligible=False,evaluation_eligible=False,source_fidelity_or_all_nine_fields_not_automatically_accepted=True)
 (output/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8");return result
def main():
 import argparse
 p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path);p.add_argument("--enable-source-assisted-fingerings",action="store_true");a=p.parse_args()
 print(json.dumps(convert_source_fingerings(a.source,a.output,enable_source_assisted_fingerings=a.enable_source_assisted_fingerings)))
if __name__=="__main__":main()
