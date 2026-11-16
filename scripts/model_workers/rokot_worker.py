"""Rokot first-system candidates; isolated environment, local files only, no gold access."""
import argparse
import json
from pathlib import Path
import time
import traceback


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--weights',required=True)
    ap.add_argument('--manifest',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--seed',type=int,default=20261113)
    ap.add_argument('--candidates',type=int,default=4)
    ap.add_argument('--max-new-tokens',type=int,default=1200)
    ap.add_argument('--temperature',type=float,default=.7)
    ap.add_argument('--top-p',type=float,default=.95)
    ap.add_argument('--max-pixels',type=int,default=524288)
    args=ap.parse_args()
    import torch
    from transformers import AutoModelForImageTextToText,AutoProcessor
    torch.set_num_threads(8)
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA required for this bounded local run')
    model=AutoModelForImageTextToText.from_pretrained(args.weights,dtype=torch.float16,
                 attn_implementation='sdpa',local_files_only=True).to('cuda').eval()
    processor=AutoProcessor.from_pretrained(args.weights,local_files_only=True,
                                           min_pixels=65536,max_pixels=args.max_pixels)
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    rows=[json.loads(s) for s in Path(args.manifest).read_text(encoding='utf8').splitlines()]
    for idx,row in enumerate(rows):
        # Only these two fields are used for inference. No ABC/reference is opened.
        uid,image=row['id'],row['image']
        for k in range(args.candidates):
            target=out/f'{uid}_c{k:02d}.json'
            if target.exists() and json.loads(target.read_text(encoding='utf8')).get('ok'):
                continue
            started=time.monotonic()
            record={'id':uid,'candidate':k,'greedy':k==0,'seed':args.seed+idx*1000+k,
                    'temperature':None if k==0 else args.temperature,'top_p':None if k==0 else args.top_p}
            try:
                torch.manual_seed(record['seed'])
                messages=[{'role':'user','content':[{'type':'image','image':image},
                           {'type':'text','text':'Transcribe this staff to rokot-ABC.'}]}]
                inputs=processor.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,
                          return_dict=True,return_tensors='pt').to('cuda')
                for key in ('pixel_values','pixel_values_videos'):
                    if key in inputs:
                        inputs[key]=inputs[key].to(torch.float16)
                options={'max_new_tokens':args.max_new_tokens,'do_sample':k>0,'use_cache':True}
                if k:
                    options.update(temperature=args.temperature,top_p=args.top_p)
                with torch.inference_mode():
                    generated=model.generate(**inputs,**options)
                tokens=generated[0][inputs['input_ids'].shape[1]:]
                text=processor.decode(tokens,skip_special_tokens=True)
                record.update(ok=True,text=text,tokens=len(tokens),truncated=len(tokens)>=args.max_new_tokens,
                              peak_gpu_bytes=torch.cuda.max_memory_allocated())
                del inputs,generated,tokens
            except Exception:
                record.update(ok=False,error=traceback.format_exc())
                torch.cuda.empty_cache()
            record['seconds']=time.monotonic()-started
            target.write_text(json.dumps(record,ensure_ascii=False),encoding='utf8')
            print(uid,k,record['ok'],round(record['seconds'],1),record.get('tokens'),flush=True)
            if not record['ok'] and 'OutOfMemory' in record.get('error',''):
                raise RuntimeError('Insufficient free GPU memory; run recorded without silently switching model/precision')


if __name__=='__main__':
    main()
