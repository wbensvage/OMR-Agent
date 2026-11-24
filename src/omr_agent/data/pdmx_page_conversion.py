"""Explicit page conversion engineering profile; no global converter default change."""
import argparse,json,hashlib,subprocess,sys
from pathlib import Path
from omr_agent.config import REPO_ROOT,load_yaml
from omr_agent.data.pdmx import xml_root
from omr_agent.abc.tools import abc2xml
from omr_agent.abc.musicxml import parse
from omr_agent.data.pdmx_field_compare import compare
def convert_page_xml(source,output,*,preserve_empty_voices=False):
    source=Path(source).resolve();output=Path(output).resolve()
    if output.exists():raise ValueError("Output exists; choose new version")
    xml=source.read_bytes();root=xml_root(xml);view=parse(xml)
    cfg=load_yaml(REPO_ROOT/"configs/pdmx.yaml");converter=(REPO_ROOT/cfg["stock_converter"]).resolve()
    flags=[*cfg["converter_flags"]]
    if preserve_empty_voices:flags.append("--wev")
    output.mkdir(parents=True)
    cp=subprocess.run([sys.executable,"-I","-X","utf8",str(converter),*flags,str(source)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=90)
    (output/"conversion.log").write_text(cp.stderr,encoding="utf-8")
    result=dict(profile="page-conversion-stock174-wev-v1" if preserve_empty_voices else "page-conversion-stock174-base-v1",source=str(source),input_sha256=hashlib.sha256(xml).hexdigest(),converter_sha256=hashlib.sha256(converter.read_bytes()).hexdigest(),flags=flags,returncode=cp.returncode,source_staves=view.n_staves,training_eligible=False,evaluation_eligible=False)
    if cp.returncode or not cp.stdout.strip():result["status"]="conversion_failed"
    else:
        (output/"C0.abc").write_text(cp.stdout,encoding="utf-8")
        readers={}
        for version in ("v238","v245"):
            r=abc2xml(cp.stdout,version);d=dict(ok=r.ok)
            if r.ok:
                d["staves"]=parse(r.output).n_staves;d["source_fields"]=compare(xml,r.output,max_examples=1)
            readers[version]=d
        staff_ok=all(d.get("staves")==view.n_staves for d in readers.values())
        pitch_ok=all(d.get("source_fields",{}).get("fields",{}).get("pitched_events",{}).get("equal",False) for d in readers.values())
        hidden=any(e.get("print-object")=="no" for e in root.findall(".//staff-details"))
        result.update(readers=readers,source_staff_count_preserved=staff_ok,pitched_events_preserved=pitch_ok,source_hidden_staff_hint=hidden,
            status="structure_checked_engineering_only" if staff_ok and pitch_ok and not hidden else "held_structure_or_visibility_review")
    result["limits"]=["Derived page MusicXML only; staff/pitch checks do not certify notation/voice/PDF alignment",
        "Work title and part labels are retained; whether to print them on an internal source page remains unverified",
        "No training/evaluation or independent source acceptance"]
    (output/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return result
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("source",type=Path);p.add_argument("output",type=Path);p.add_argument("--preserve-empty-voices",action="store_true")
    a=p.parse_args();r=convert_page_xml(a.source,a.output,preserve_empty_voices=a.preserve_empty_voices)
    print(json.dumps(dict(status=r["status"],formal_use=False)))
if __name__=="__main__":main()
