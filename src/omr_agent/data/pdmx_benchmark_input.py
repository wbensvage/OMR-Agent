"""CPU IO smoke for existing development bundles, not model inference or training."""
import argparse,hashlib,json,shutil
from pathlib import Path
from PIL import Image
from omr_agent.data.pdmx_bundle import load_bundle,development_input
from omr_agent.data.pdmx_synth_fixture import load_synth_fixture,synth_development_input
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load_benchmark_inputs(root,*,kind,condition,purpose="development",revision=None,limit=None):
    if purpose!="development":raise ValueError("Benchmark smoke permits development only")
    if limit is not None and (type(limit) is not int or limit<1):raise ValueError("Positive integer limit required")
    root=Path(root).resolve()
    if kind=="bundle":
        if condition not in ("C0","C1","C2"):raise ValueError("Bundle condition must be C0/C1/C2")
        rows=load_bundle(root,purpose="development")
    elif kind=="synth":
        if condition!="official":raise ValueError("Synthetic fixture requires explicit official condition")
        if not revision:raise ValueError("Pinned revision required")
        rows=load_synth_fixture(root,expected_revision=revision,purpose="development")
    else:raise ValueError("Unknown adapter kind")
    result=[]
    for row in rows[:limit]:
        if row.get("training_eligible") is not False or row.get("evaluation_eligible") is not False:raise ValueError("Development input cannot upgrade formal eligibility")
        entry=development_input(root,row,condition) if kind=="bundle" else synth_development_input(root,row)
        image=entry.get("image_png") if kind=="bundle" else entry.get("image")
        if image is None:raise ValueError("Source image is missing; SVG self-render is not substituted")
        image=Path(image);label=Path(entry["candidate_abc"])
        text=label.read_text(encoding="utf-8-sig")
        if not text.strip():raise ValueError("Empty candidate label")
        with Image.open(image) as img:
            img.load();width,height=img.size;image_format=img.format;mode=img.mode
        if width<1 or height<1:raise ValueError("Invalid decoded image")
        sid=row["sample_id"]
        stable=hashlib.sha256((str(root)+"\0"+kind+"\0"+sid).encode()).hexdigest()[:20]
        result.append(dict(id="pdmx_"+stable,sample_id=sid,image=str(image.resolve()),candidate_abc=str(label.resolve()),condition=condition,kind=kind,
          width=width,height=height,image_format=image_format,image_mode=mode,image_sha256=digest(image),candidate_sha256=digest(label),candidate_utf8_bytes=len(text.encode("utf-8")),
          image_origin=entry.get("image_origin"),bundle_root=str(root),source_manifest_sha256=digest(root/"manifest.jsonl"),reference_abc=None,
          purpose="development",training_eligible=False,evaluation_eligible=False,model_inference_executed=False))
    if len({r["id"] for r in result})!=len(result):raise ValueError("Duplicate benchmark input IDs")
    return result
def export_benchmark_inputs(root,output,**kwargs):
    output=Path(output).resolve()
    if output.exists():raise ValueError("Output exists; choose a new directory")
    rows=load_benchmark_inputs(root,**kwargs)
    output.mkdir(parents=True,exist_ok=False);(output/"images").mkdir()
    worker=[]
    for r in rows:
        # Existing copista worker caches by image.stem. Stage unique IDs to avoid
        # silently colliding fixed_source.png filenames from different samples.
        suffix={"PNG":".png","JPEG":".jpg","TIFF":".tiff"}.get(r["image_format"],Path(r["image"]).suffix)
        dest=output/"images"/(r["id"]+suffix);shutil.copyfile(r["image"],dest)
        if digest(dest)!=r["image_sha256"]:raise ValueError("Staged image checksum mismatch")
        r["source_image"]=r["image"];r["image"]=str(dest)
        worker.append(dict(id=r["id"],image=str(dest)))
    if len({Path(r["image"]).stem for r in worker})!=len(worker):raise ValueError("Worker image.stem collision")
    for name,values in (("inputs.jsonl",rows),("copista_manifest.jsonl",worker)):
        (output/name).write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in values),encoding="utf-8")
    receipt=dict(rows=len(rows),cpu_images_decoded=len(rows),candidate_labels_read=len(rows),worker_manifest="copista_manifest.jsonl",
      worker_contract="id/image only; unique image.stem; candidate labels remain outside model inference manifest",
      model_inference_executed=False,training_executed=False,formal_metrics_computed=False,training_eligible=False,evaluation_eligible=False,
      limits=["IO smoke does not establish image/label musical correspondence","No tokenizer/model/checkpoint/GPU was loaded","Development samples are not an unseen benchmark"])
    (output/"receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf-8")
    return receipt
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument("root",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--kind",required=True,choices=("bundle","synth"));p.add_argument("--condition",required=True,choices=("C0","C1","C2","official"))
    p.add_argument("--revision");p.add_argument("--purpose",default="development");p.add_argument("--limit",type=int)
    a=p.parse_args();print(json.dumps(export_benchmark_inputs(a.root,a.output,kind=a.kind,condition=a.condition,revision=a.revision,purpose=a.purpose,limit=a.limit)))
if __name__=="__main__":main()
