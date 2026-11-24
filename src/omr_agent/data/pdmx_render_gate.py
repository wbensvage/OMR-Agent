"""Strict development drawing gate; no source or formal-use certification."""
import subprocess
from pathlib import Path
from omr_agent.abc.tools import paths
from omr_agent.abc.svg_compare import compare_svg
def validate_drawing(before,after,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    reports={}
    for label,text in (("before",before),("after",after)):
        folder=output/label;folder.mkdir()
        source=folder/"input.abc";source.write_text(text,encoding="utf-8")
        p=subprocess.run([paths()["abcm2ps"],"-k","32768","-v","-O","score.svg",str(source.resolve())],cwd=folder,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=30)
        msg=p.stdout+p.stderr;(folder/"render.log").write_text(msg,encoding="utf-8")
        reports[label]=dict(returncode=p.returncode,errors=[s for s in msg.splitlines() if "error:" in s.lower()])
    a=sorted((output/"before").glob("*.svg"));b=sorted((output/"after").glob("*.svg"))
    pages=[compare_svg(x.read_bytes(),y.read_bytes()) for x,y in zip(a,b)]
    same=bool(a) and len(a)==len(b) and all(p["drawing_tree_equal"] for p in pages)
    ok=same and all(v["returncode"]==0 and not v["errors"] for v in reports.values())
    return dict(ok=ok,before_pages=len(a),after_pages=len(b),pages=pages,renderers=reports,
        output=str(output.resolve()),source_correctness_accepted=False,
        reason="strict_drawing_preserved" if ok else "baseline_or_proposal_render_error_or_drawing_difference")
