"""Executed ONLY in the isolated copista environment; input/output are JSON/files.

RTX 2080 has no native bfloat16. A documented local runtime compatibility shim
selects float16 autocast for the upstream detector, without editing its checkout.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--repo',required=True)
    ap.add_argument('--weights',required=True)
    ap.add_argument('--manifest',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--size',choices=['28m','2m'],default='28m')
    ap.add_argument('--features-only',action='store_true')
    args=ap.parse_args()
    sys.path.insert(0,str(Path(args.repo)/'src'))
    import torch
    torch.set_num_threads(8)
    if torch.cuda.is_available() and torch.cuda.get_device_capability()[0] < 8:
        original=torch.autocast
        def autocast(device_type,*a,**kw):
            if device_type=='cuda' and kw.get('dtype')==torch.bfloat16:
                kw['dtype']=torch.float16
            return original(device_type,*a,**kw)
        torch.autocast=autocast
    weights=Path(args.weights)
    filename='v7_obj-recall-30m_best.pt' if args.size=='28m' else 'v7_obj-recall_best.pt'
    os.environ['COPISTERIA_DETECTOR']=str(weights/'small'/filename)
    from copisteria import read
    from copisteria.pipeline import transcribe, detections
    import copisteria.detect as detection_module
    detector=detection_module.Detector()
    detection_module.Detector=lambda *a,**kw: detector  # reuse identical eval-mode model across pages
    device='cuda' if torch.cuda.is_available() else 'cpu'
    model=None if args.features_only else read.load_model(weights/'evidence-2m.pt',device)
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    rows=[json.loads(s) for s in Path(args.manifest).read_text(encoding='utf8').splitlines()]
    with (out/'status.jsonl').open('a',encoding='utf8') as f:
        for row in rows:
            if 'skip' in row:
                continue
            image=Path(row['image'])
            started=time.monotonic()
            status={'id':row['id'],'model':args.size,'device':device,'autocast':'fp16_on_pre_ampere'}
            if (out/f'{image.stem}.musicxml').exists() and not args.features_only:
                print('cached',row['id'],flush=True); continue
            try:
                if args.features_only:
                    (out/f'{row["id"]}.detections.json').write_text(json.dumps(detections(image)),encoding='utf8')
                else:
                    xml=transcribe(image,model,device=device)
                    (out/f'{image.stem}.musicxml').write_text(xml,encoding='utf8')
                status['ok']=True
            except Exception:
                status.update(ok=False,error=traceback.format_exc())
                if device=='cuda':
                    torch.cuda.empty_cache()
            status['seconds']=time.monotonic()-started
            f.write(json.dumps(status)+'\n'); f.flush()
            print(json.dumps(status),flush=True)


if __name__=='__main__':
    main()
