"""Opt-in per-note fingering preservation, no change to stock converter."""
import argparse,json,hashlib,subprocess,sys
from pathlib import Path
from omr_agent.config import REPO_ROOT,load_yaml
OLD=b"            if not isTab: note.before += ['!%s!' % finger.text] # fingering goes before chord (addChord)"
NEW=b"            if not isTab:\n                if finger.text in ('0','1','2','3','4','5'): note.ntdec += '!%s!' % finger.text\n                else: note.before += ['!%s!' % finger.text]"
def derive_profile(source):
    if source.count(OLD)!=1:raise ValueError("Stock fingering context is not unique")
    return source.replace(OLD,NEW,1)
def convert_fingering_profile(source,output,*,preserve_note_fingerings=False,preserve_empty_voices=False):
    source=Path(source).resolve();output=Path(output).resolve()
    if output.exists():raise ValueError("Output exists")
    cfg=load_yaml(REPO_ROOT/"configs/pdmx.yaml")
    stock=(REPO_ROOT/cfg["stock_converter"]).resolve()
    code=stock.read_bytes();output.mkdir(parents=True,exist_ok=False)
    engine=stock
    if preserve_note_fingerings:
        engine=output/"profile_converter.py";engine.write_bytes(derive_profile(code))
    flags=list(cfg["converter_flags"])
    if preserve_empty_voices:flags.append("--wev")
    cp=subprocess.run([sys.executable,"-I","-X","utf8",str(engine),*flags,str(source)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=90)
    (output/"conversion.log").write_text(cp.stderr,encoding="utf-8")
    if cp.stdout:(output/"C0.abc").write_text(cp.stdout,encoding="utf-8")
    r=dict(profile="stock174-per-note-fingering-development-v1" if preserve_note_fingerings else "stock174-baseline",
      preserve_note_fingerings=preserve_note_fingerings,preserve_empty_voices=preserve_empty_voices,
      source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),stock_sha256=hashlib.sha256(code).hexdigest(),
      executed_converter_sha256=hashlib.sha256(engine.read_bytes()).hexdigest(),returncode=cp.returncode,
      original_stock_unchanged=stock.read_bytes()==code,training_eligible=False,evaluation_eligible=False)
    (output/"result.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    return r
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--preserve-note-fingerings",action="store_true");p.add_argument("--preserve-empty-voices",action="store_true")
    a=p.parse_args();print(json.dumps(convert_fingering_profile(a.source,a.output,preserve_note_fingerings=a.preserve_note_fingerings,preserve_empty_voices=a.preserve_empty_voices)))
if __name__=="__main__":main()
