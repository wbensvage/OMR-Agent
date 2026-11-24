"""Explicit source-reviewed development renderer; never replace the default tool."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
PROFILE="source-reviewed-development-v1"
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def validate_plan(source,engine,plan_path):
    plan_path=Path(plan_path).resolve()
    p=json.loads(plan_path.read_text(encoding="utf-8"))
    if p.get("profile")!=PROFILE or p.get("training_eligible") is not False or p.get("evaluation_eligible") is not False:
        raise ValueError("Development profile/eligibility not explicit")
    if p.get("input_sha256")!=digest(source) or p.get("engine_sha256")!=digest(engine):
        raise ValueError("Source or engine SHA mismatch")
    if not p.get("evidence") or p.get("source_visual_reviewed") is not True:
        raise ValueError("Source review evidence required")
    for e in p["evidence"]:
        rel=Path(e["path"])
        if rel.is_absolute() or ".." in rel.parts or ":" in str(rel):
            raise ValueError("Unsafe evidence path")
        path=(plan_path.parent/rel).resolve()
        if not path.is_relative_to(plan_path.parent) or digest(path)!=e["sha256"]:
            raise ValueError("Evidence SHA mismatch")
    return p
def render_development(source,output,*,engine,experimental=False,plan=None,purpose="development",runtime_bin=None):
    if purpose!="development":raise ValueError("Formal use not cleared")
    source=Path(source).resolve();output=Path(output).resolve();engine=Path(engine).resolve()
    if output.exists():raise ValueError("Output exists; choose new version")
    if experimental:
        if plan is None:raise ValueError("Explicit source-reviewed plan required")
        validate_plan(source,engine,plan)
    elif plan is not None:
        raise ValueError("Plan provided without explicit experiment")
    env=dict(os.environ)
    env.pop("PDMX_SECONDARY_CLEF_PROFILE",None)
    # Preserve the historical Windows setup when present; other hosts inherit PATH.
    if runtime_bin is None and os.name == "nt" and Path("C:/msys64/usr/bin").is_dir():
        runtime_bin = "C:/msys64/usr/bin"
    if runtime_bin is not None:
        runtime_path = Path(runtime_bin).resolve()
        if not runtime_path.is_dir():
            raise ValueError("Runtime bin directory does not exist")
        env["PATH"] = str(runtime_path) + os.pathsep + env.get("PATH", "")
    if experimental:env["PDMX_SECONDARY_CLEF_PROFILE"]=PROFILE
    output.mkdir(parents=True,exist_ok=False)
    args=[str(engine),"-k","32768","-v","-O","score.svg",str(source)]
    cp=subprocess.run(args,cwd=output,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=90)
    log=cp.stdout+cp.stderr;(output/"render.log").write_text(log,encoding="utf-8")
    result=dict(profile=PROFILE if experimental else "official-baseline-default",input_sha256=digest(source),
        engine_sha256=digest(engine),plan_sha256=digest(plan) if plan else None,returncode=cp.returncode,
        error_lines=[s for s in log.splitlines() if "error:" in s.lower()],
        svg_pages=[x.name for x in sorted(output.glob("*.svg"))],training_eligible=False,evaluation_eligible=False,
        visual_acceptance=False,system_renderer_replaced=False)
    (output/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return result
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--engine",type=Path,required=True);p.add_argument("--experimental-secondary-clef",action="store_true")
    p.add_argument("--source-reviewed-plan",type=Path)
    p.add_argument("--runtime-bin",type=Path,help="Optional directory containing engine runtime libraries")
    a=p.parse_args()
    print(json.dumps(render_development(a.source,a.output,engine=a.engine,experimental=a.experimental_secondary_clef,plan=a.source_reviewed_plan,runtime_bin=a.runtime_bin)))
if __name__=="__main__":main()
