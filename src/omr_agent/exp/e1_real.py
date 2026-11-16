"""Reference-free symbolic judge on genuine OMR predictions from independent engraving.

Report raw-model XML error and XML->ABC->XML drift separately. The evaluated
candidate is converted ABC. All-wrong inputs are not dropped; missing outputs
are reported explicitly. AUROC is undefined if all candidates contain errors.
"""
import collections
import json
import hashlib
from multiprocessing import Pool
from pathlib import Path

from omr_agent.config import paths
from omr_agent.abc import tools, musicxml
from omr_agent.eval.metrics import note_error,omr_ned
from omr_agent.exp.e1_syn import _analyse
from omr_agent.judge.symbolic import SymbolicJudge
from omr_agent.utils.runs import new_run, write_json


def _job(args):
    row, model, cfg=args
    pred=Path(paths()['real_predictions'])/model/f"{row['id']}.musicxml"
    gold=tools.abc2xml(Path(row['abc_path']).read_text(encoding='utf8'))
    if not gold.ok:
        return {'page':row['id'],'model':model,'skip':'unreadable_reference'}
    gv=musicxml.parse(gold.output)
    if not pred.exists():
        report=SymbolicJudge(**cfg['judge']).judge('')
        return {'page':row['id'],'work':row['work'],'split':row['split'],'model':model,
                'kind':'real','vi':model,'ops':[],'score':report.score,'checks':report.checks,
                'err':1.,'raw_model_error':1.,'conversion_drift':None,'omr_ned':1.,
                'abc':'','conversion_messages':[],'details':report.details,'missing_output':True}
    raw=pred.read_text(encoding='utf8')
    converted=tools.xml2abc(raw)
    abc=converted.output or ''
    report=SymbolicJudge(**cfg['judge']).judge(abc)
    try:
        rv=musicxml.parse(raw)
    except Exception:
        rv=None
    return {'page':row['id'],'work':row['work'],'split':row['split'],'model':model,
            'kind':'real','vi':model,'ops':[], 'score':report.score,'checks':report.checks,
            'err':note_error(report.artifacts['view'],gv),'raw_model_error':note_error(rv,gv),
            'conversion_drift':note_error(report.artifacts['view'],rv) if rv is not None else None,
            'raw_xml_sha256':hashlib.sha256(raw.encode()).hexdigest(),
            'omr_ned':omr_ned(report.artifacts['xml'],gold.output) if cfg.get('community_metric') else None,
            'abc':abc,'conversion_messages':converted.messages,'details':report.details}


def run(cfg):
    dest=new_run(cfg['name'],cfg)
    pages=[json.loads(s) for s in Path(paths()['real_subset']).read_text(encoding='utf8').splitlines()]
    rows=[]
    jobs=[(row,model,cfg) for row in pages if row['split'] in cfg['splits'] and 'skip' not in row
          for model in cfg['models']]
    with (dest/'rows.jsonl').open('w',encoding='utf8') as f, Pool(cfg['workers']) as pool:
        for r in pool.imap_unordered(_job,jobs):
            rows.append(r); f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush()
    valid=[r for r in rows if 'skip' not in r]
    metrics={'skipped':[r for r in rows if 'skip' in r]}
    for split in cfg['splits']:
        sr=[r for r in valid if r['split']==split]
        if not sr:
            continue
        metrics[split]=_analyse(sr)
        metrics[split].pop('false_alarm',None)  # no clean-reference candidate is submitted to the judge here
        metrics[split]['n_zero_error']=sum(r['err']==0 for r in sr)
        drift=[r['conversion_drift'] for r in sr if r['conversion_drift'] is not None]
        metrics[split]['mean_conversion_drift']=sum(drift)/len(drift) if drift else None
        metrics[split]['per_model']={m:{'n':len(rs),'mean_event_error':sum(r['err'] for r in rs)/len(rs),
                                    'mean_raw_model_error':sum(r['raw_model_error'] for r in rs)/len(rs)}
             for m in cfg['models'] if (rs:=[r for r in sr if r['model']==m])}
        measured=[{**r,'err':r['omr_ned']} for r in sr if r['omr_ned'] is not None]
        metrics[split]['omr_ned_coverage']={'n':len(measured),'total':len(sr)}
        if measured:
            metrics[split]['omr_ned_analysis']=_analyse(measured)
            metrics[split]['omr_ned_analysis'].pop('false_alarm',None)
    write_json(dest/'metrics.json',metrics)
    return dest
