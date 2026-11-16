"""Initial H2 probe: cross-engine pixel vs detector-symbol histogram comparison.

No gold symbol features are supplied to either judge. References only generate
controlled candidates and evaluate error. This tests a specific representation,
not a universal assertion that every symbolic method beats every pixel method.
"""
import collections
import json
import random
import subprocess
import hashlib
import shutil
from pathlib import Path

from omr_agent.config import paths, REPO_ROOT
from omr_agent.abc import tools, musicxml
from omr_agent.abc.render import abcm2ps_png
from omr_agent.eval.metrics import note_error, spearman, bootstrap_ci
from omr_agent.models.corrupt import corrupt
from omr_agent.judge.render_compare import pixel_distance,symbol_features,symbol_distance
from omr_agent.utils.runs import new_run,write_json


def finish(dest):
    dest=Path(dest)
    # Preparation and detector evaluation can happen in separate invocations. Keep
    # the actual finishing code as well as the original preparation snapshot.
    shutil.copytree(REPO_ROOT/'src',dest/'finish_snapshot/src',dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copyfile(REPO_ROOT/'scripts/model_workers/copista_worker.py',dest/'finish_snapshot/copista_worker.py')
    write_json(dest/'finish_provenance.json',{'worker_sha256':hashlib.sha256(
               (REPO_ROOT/'scripts/model_workers/copista_worker.py').read_bytes()).hexdigest(),
               'comparison_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    cfg=json.loads((dest/'e2_config.json').read_text(encoding='utf8'))
    p=paths()
    features=dest/'detections'
    image_rows=[json.loads(s) for s in (dest/'images.jsonl').read_text(encoding='utf8').splitlines()]
    # Candidates in separate directories can share a file basename. Use an explicit
    # path-keyed ID so no detection output is overwritten by a different image.
    ids={r['image']:hashlib.sha256(r['image'].encode()).hexdigest()[:20] for r in image_rows}
    (dest/'detector_images.jsonl').write_text(''.join(json.dumps({'id':ids[r['image']],'image':r['image']})+'\n' for r in image_rows),encoding='utf8')
    cmd=[p['model_envs']['copista'],'-X','utf8',str(REPO_ROOT/'scripts/model_workers/copista_worker.py'),
         '--repo',str(Path(p['external_root'])/'copisteria'),
         '--weights',str(Path(p['weights_root'])/'copista'),'--manifest',str(dest/'detector_images.jsonl'),
         '--out',str(features),'--size',cfg['detector'],'--features-only']
    with (dest/'detector.log').open('w',encoding='utf8') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,cwd=REPO_ROOT)
    rows=[json.loads(s) for s in (dest/'candidates.jsonl').read_text(encoding='utf8').splitlines()]
    out=[]
    for row in rows:
        if 'skip' in row:
            continue
        def get(image):
            raw=json.loads((features/f'{ids[image]}.detections.json').read_text(encoding='utf8'))
            return symbol_features(raw)
        row['pixel_cross']=pixel_distance(row['input_image'],row['candidate_image'])
        row['symbol_cross']=symbol_distance(get(row['input_image']),get(row['candidate_image']))
        row['pixel_same']=pixel_distance(row['same_engine_image'],row['candidate_image'])
        row['symbol_same']=symbol_distance(get(row['same_engine_image']),get(row['candidate_image']))
        out.append(row)
    (dest/'rows.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in out),encoding='utf8')
    metrics={}
    for split in cfg['splits']:
        groups=collections.defaultdict(list)
        for r in out:
            if r['split']==split:
                groups[r['work']].append(r)
        def correlation(gs,key):
            rs=[r for g in gs for r in g]
            return spearman([r[key] for r in rs],[r['err'] for r in rs])
        g=list(groups.values())
        summary={'n':sum(map(len,g)),'works':len(g)}
        for key in ('pixel_cross','symbol_cross','pixel_same','symbol_same'):
            f=lambda gs,k=key:correlation(gs,k)
            summary[key]={'rho':f(g),'ci95':bootstrap_ci(g,f,n=500)}
        f=lambda gs:correlation(gs,'symbol_cross')-correlation(gs,'pixel_cross')
        summary['cross_symbol_minus_pixel']={'value':f(g),'ci95':bootstrap_ci(g,f,n=500)}
        metrics[split]=summary
    metrics['representation']='detector visual-symbol histogram; not complete musical-symbol reconstruction'
    metrics['skipped']=[r for r in rows if 'skip' in r]
    write_json(dest/'metrics.json',metrics)
    return dest


def run(cfg):
    dest=new_run(cfg['name'],cfg)
    write_json(dest/'e2_config.json',cfg)
    source=[json.loads(s) for s in Path(paths()['real_subset']).read_text(encoding='utf8').splitlines()]
    count=collections.Counter(); selected=[]
    for row in source:
        if 'skip' not in row and row['split'] in cfg['splits'] and count[row['work']]<cfg['pages_per_work']:
            count[row['work']]+=1; selected.append(row)
    rng=random.Random(cfg['seed']); images={}; candidates=[]
    for row in selected:
        abc=Path(row['abc_path']).read_text(encoding='utf8')
        gold=tools.abc2xml(abc)
        gv=musicxml.parse(gold.output)
        variants=[('clean',abc,[])]
        for op in cfg['ops']:
            text,edits=corrupt(abc,cfg['edits'],rng,ops=[op])
            variants.append((op,text,[vars(e) for e in edits]))
        clean_image=None
        for kind,text,edits in variants:
            uid=f"{row['id']}_{kind}"
            folder=dest/'renders'/uid
            image=folder/f'{uid}.png'
            record={'page':row['id'],'work':row['work'],'split':row['split'],'kind':kind,
                    'input_image':row['image'],'candidate_image':str(image),'edits':edits,'abc':text}
            try:
                record['render']=abcm2ps_png(text,folder,image)
                result=tools.abc2xml(text)
                record['err']=note_error(musicxml.parse(result.output) if result.ok else None,gv)
                if kind=='clean':
                    clean_image=str(image)
                record['same_engine_image']=clean_image
                for im in (row['image'],str(image)):
                    images[im]={'id':Path(im).stem,'image':im}
            except Exception as error:
                record['skip']=repr(error)
            candidates.append(record)
        print(row['id'],flush=True)
    (dest/'candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in candidates),encoding='utf8')
    (dest/'images.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in images.values()),encoding='utf8')
    return dest if cfg.get('prepare_only') else finish(dest)
