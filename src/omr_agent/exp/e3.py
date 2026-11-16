"""Bounded first-system best-of-N experiment with actual rokot sampling.

Primary judge = fixed equal-weight symbolic + visual-symbol distance. Also report
both single-signal ablations. Oracle error is used only by the evaluator.
"""
import collections
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from omr_agent.config import REPO_ROOT,paths
from omr_agent.abc import tools,musicxml
from omr_agent.abc.render import abcm2ps_png
from omr_agent.eval.metrics import note_error,bootstrap_ci,omr_ned
from omr_agent.judge.symbolic import SymbolicJudge
from omr_agent.judge.render_compare import symbol_features,symbol_distance
from omr_agent.judge.combine import combined_score
from omr_agent.agent.best_of_n import select
from omr_agent.utils.runs import new_run,write_json


def extract_abc(text):
    block=re.search(r'```(?:abc)?\s*\n(.*?)```',text,re.S|re.I)
    if block:
        text=block.group(1)
    start=re.search(r'^X:',text,re.M)
    return text[start.start():].strip()+'\n' if start else text.strip()+'\n'


def analyse(rows,cfg):
    metrics={}
    for split in cfg['splits']:
        by_work=collections.defaultdict(list)
        pages=collections.defaultdict(list)
        for r in rows:
            if r['split']==split:
                pages[r['page']].append(r)
        for page,rs in pages.items():
            by_work[rs[0]['work']].append(sorted(rs,key=lambda r:r['candidate']))
        groups=list(by_work.values())
        out={'n_pages':len(pages),'n_works':len(groups)}
        for n in cfg['candidate_counts']:
            for key in ('combined','symbolic','visual'):
                def stat(gs,quantity):
                    pools=[pool[:n] for group in gs for pool in group]
                    baseline=sum(pool[0]['err'] for pool in pools)/len(pools)
                    chosen=sum(pool[select(pool,key)]['err'] for pool in pools)/len(pools)
                    oracle=sum(min(r['err'] for r in pool) for pool in pools)/len(pools)
                    if quantity=='baseline': return baseline
                    if quantity=='chosen': return chosen
                    if quantity=='oracle': return oracle
                    return (baseline-chosen)/(baseline-oracle) if baseline>oracle else float('nan')
                ratio=lambda gs:stat(gs,'gain_fraction')
                out[f'N{n}/{key}']={q:stat(groups,q) for q in ('baseline','chosen','oracle','gain_fraction')}
                out[f'N{n}/{key}']['gain_fraction_ci95']=bootstrap_ci(groups,ratio,n=500)
        metrics[split]=out
    return metrics


def run(cfg):
    dest=new_run(cfg['name'],cfg); p=paths()
    shutil.copyfile(p['rokot_subset'],dest/'selection.jsonl')
    cmd=[p['model_envs']['rokot'],'-X','utf8',str(REPO_ROOT/'scripts/model_workers/rokot_worker.py'),
         '--weights',str(Path(p['weights_root'])/'rokot'),'--manifest',p['rokot_subset'],
         '--out',str(dest/'raw'),'--seed',str(cfg['seed']),'--candidates',str(cfg['candidates']),
         '--max-new-tokens',str(cfg['max_new_tokens']),'--temperature',str(cfg['temperature']),
         '--top-p',str(cfg['top_p']),'--max-pixels',str(cfg.get('max_pixels',524288))]
    with (dest/'generation.log').open('w',encoding='utf8') as log:
        subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT,cwd=REPO_ROOT)
    selected=[json.loads(s) for s in Path(p['rokot_subset']).read_text(encoding='utf8').splitlines()]
    rows=[]; image_ids={}
    judge=SymbolicJudge(**cfg['judge'])
    for page in selected:
        gold=tools.abc2xml(Path(page['abc_path']).read_text(encoding='utf8'))
        gv=musicxml.parse(gold.output)
        image_ids[page['image']]=page['id']+'_input'
        for k in range(cfg['candidates']):
            raw=json.loads((dest/'raw'/f"{page['id']}_c{k:02d}.json").read_text(encoding='utf8'))
            abc=extract_abc(raw.get('text',''))
            report=judge.judge(abc)
            r={'page':page['id'],'work':page['work'],'split':page['split'],'candidate':k,
               'abc':abc,'err':note_error(report.artifacts['view'],gv),'symbolic':report.score,
               'checks':report.checks,'visual':1.,'input_image':page['image'],
               'omr_ned':omr_ned(report.artifacts['xml'],gold.output) if cfg.get('community_metric') else None,
               'generation_ok':raw['ok'],'truncated':raw.get('truncated')}
            try:
                folder=dest/'renders'/f"{page['id']}_c{k:02d}"
                image=folder/f"{page['id']}_c{k:02d}.png"
                abcm2ps_png(abc,folder,image)
                r['candidate_image']=str(image)
                image_ids[str(image)]=f"{page['id']}_c{k:02d}"
            except Exception as error:
                r['render_error']=repr(error)
            rows.append(r)
    manifest=dest/'images.jsonl'
    manifest.write_text(''.join(json.dumps({'id':uid,'image':im})+'\n' for im,uid in image_ids.items()),encoding='utf8')
    cmd=[p['model_envs']['copista'],'-X','utf8',str(REPO_ROOT/'scripts/model_workers/copista_worker.py'),
         '--repo',str(Path(p['external_root'])/'copisteria'),'--weights',str(Path(p['weights_root'])/'copista'),
         '--manifest',str(manifest),'--out',str(dest/'detections'),'--size',cfg['visual_detector'],'--features-only']
    with (dest/'detector.log').open('w',encoding='utf8') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,cwd=REPO_ROOT)
    for r in rows:
        if 'candidate_image' in r:
            def features(im):
                file=dest/'detections'/f'{image_ids[im]}.detections.json'
                return symbol_features(json.loads(file.read_text(encoding='utf8')))
            r['visual']=symbol_distance(features(r['input_image']),features(r['candidate_image']))
        r['combined']=combined_score(r['symbolic'],r['visual'],cfg['combined_weights'])
    (dest/'rows.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    metrics=analyse(rows,cfg)
    measured=[{**r,'err':r['omr_ned']} for r in rows if r['omr_ned'] is not None]
    # Require full candidate pools; never improve reported ranking by dropping failures.
    if len(measured)==len(rows):
        metrics['omr_ned_analysis']=analyse(measured,cfg)
    metrics['omr_ned_coverage']={'n':len(measured),'total':len(rows)}
    write_json(dest/'metrics.json',metrics)
    return dest
