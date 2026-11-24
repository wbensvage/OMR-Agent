"""Opt-in diagnostic reader fork: explicit tied-stop accidentals update bar state.

Original vendor readers and the default tools API are never changed. This is
not a general ABC accidental-scope implementation or a source correctness gate.
Both supported readers receive the same mechanical patch.
"""
from pathlib import Path
import contextlib,copy,hashlib,importlib.util,io
from omr_agent.abc.tools import ToolResult
VENDOR_SHA={"v238":"1970037022929dacf101934143a0ed686d55dd7a021a51852ce8afe373e1cdbd","v245":"b91a746c96db15494e5cb93e10425fc1202442e05bd5a0bff5e871571f5c4200"}
PROFILE="explicit-tied-stop-bar-state-v1"
def materialize_profile(version,derived_root):
    if version not in VENDOR_SHA:raise ValueError("unsupported reader")
    from omr_agent.config import paths
    src=Path(paths()["abc2xml"][version]);blob=src.read_bytes()
    if hashlib.sha256(blob).hexdigest()!=VENDOR_SHA[version]:raise ValueError("vendor SHA mismatch")
    text=blob.decode("utf8");nl="\r\n" if "\r\n" in text else "\n"
    old="        alter = ''"+nl+"        if (note, oct) in s.ties:"
    new="        alter = ''"+nl+"        # Opt-in fork: an explicit tied-stop token still updates bar state."+nl+"        if acc and (note, oct) in s.ties:"+nl+"            s.msreAlts [(nUp, octnum)] = s.alterTab [acc]"+nl+"        if (note, oct) in s.ties:"
    if text.count(old)!=1:raise ValueError("nonunique mkPitch patch anchor")
    out=Path(derived_root)/version/"abc2xml.py";out.parent.mkdir(parents=True,exist_ok=True);newblob=text.replace(old,new).encode("utf8")
    if out.exists() and out.read_bytes()!=newblob:raise ValueError("derived path contains another implementation")
    if not out.exists():out.write_bytes(newblob)
    return out
def abc2xml_explicit_accidental_profile(text,version,derived_root,*,enable_profile=False,purpose="diagnostic"):
    if enable_profile is not True:raise ValueError("explicit enable_profile=True required")
    if purpose!="diagnostic":raise ValueError("diagnostic purpose only; no training/evaluation authorization")
    if "%%propagate-accidentals not" in text:raise ValueError("nonpropagating accidental directive outside this diagnostic profile")
    path=materialize_profile(version,derived_root)
    name="pdmx_explicit_accidental_"+version+"_"+hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:12]
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    defaults={k:copy.deepcopy(v) for k,v in vars(mod.MusicXml).items() if isinstance(v,(dict,list,set))}
    def reset():
        for k,v in defaults.items():setattr(mod.MusicXml,k,copy.deepcopy(v))
        mod.prevloc=0
    buf=io.StringIO();output=None;exc=None
    with contextlib.redirect_stderr(buf),contextlib.redirect_stdout(buf):
        try:
            reset();output=mod.fixDoctype(mod.mxm.parse(text,True,False,False))
        except Exception as e:exc=repr(e)
        finally:reset()
    messages=[x.strip() for x in buf.getvalue().splitlines() if x.strip()]
    if hasattr(mod,"getInfo"):messages.extend(x.strip() for x in mod.getInfo().splitlines() if x.strip())
    if exc:messages.append("exception "+exc)
    if isinstance(output,bytes):output=output.decode("utf8")
    return ToolResult(exc is None and bool(output),output,messages)
