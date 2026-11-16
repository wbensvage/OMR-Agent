"""Audit fixed candidate pools, judge validity, diversity and compute-scaling curves."""
import collections
import hashlib
import json
from pathlib import Path
import sys

import yaml
from omr_agent.agent.best_of_n import select
from omr_agent.eval.metrics import bootstrap_ci
from omr_agent.exp.e1_syn import _analyse
from omr_agent.exp.e3 import analyse
from omr_agent.utils.runs import new_run,write_json


def main(source):
    source=Path(source)
    rows=[json.loads(s) for s in (source/'rows.jsonl').read_text(encoding='utf8').splitlines()]
    cfg=yaml.safe_load((source/'config.yaml').read_text(encoding='utf8'))
    dest=new_run('E3_audit',{'source_run':str(source.resolve()),
          'rows_sha256':hashlib.sha256((source/'rows.jsonl').read_bytes()).hexdigest(),
          'scope':'no fitting; fixed pools, diversity, confidence intervals and judge correlation'})
    metrics={'event_performance':analyse(rows,cfg),'judge_validity':{},'diversity':{}}
    if all(r['omr_ned'] is not None for r in rows):
        metrics['omr_ned_performance']=analyse([{**r,'err':r['omr_ned']} for r in rows],cfg)
    for split in cfg['splits']:
        rs=[r for r in rows if r['split']==split]
        pages=collections.defaultdict(list)
        for r in rs: pages[r['page']].append(r)
        metrics['diversity'][split]={'pages':len(pages),'candidates':len(rs),
           'mean_distinct_texts':sum(len({r['abc'] for r in pool}) for pool in pages.values())/len(pages),
           'generation_failures':sum(not r['generation_ok'] for r in rs),
           'truncated':sum(bool(r['truncated']) for r in rs),
           'oracle_improvable_pages':sum(min(r['err'] for r in pool)<next(r['err'] for r in pool if r['candidate']==0)
                                        for pool in pages.values())}
        validity={}
        for method in ('symbolic','visual','combined'):
            candidates=[{**r,'score':r[method],'kind':'real','ops':[],'vi':r['candidate']} for r in rs]
            result=_analyse(candidates);result.pop('false_alarm',None)
            result['n_zero_error']=sum(r['err']==0 for r in candidates)
            validity[method]=result
        metrics['judge_validity'][split]=validity
    write_json(dest/'metrics.json',metrics)
    try:
        plot(rows,cfg,dest)
    except ImportError:
        pass
    print(dest)


def plot(rows,cfg,dest):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    fig,ax=plt.subplots(figsize=(7,4.2),layout='constrained')
    groups=collections.defaultdict(list)
    pages=collections.defaultdict(list)
    for r in rows:
        if r['split']=='val': pages[r['page']].append(r)
    for pool in pages.values(): groups[pool[0]['work']].append(sorted(pool,key=lambda r:r['candidate']))
    gs=list(groups.values()); ns=cfg['candidate_counts']
    for key,label,color in [('symbolic','Symbolic','#0072B2'),('visual','Visual symbols','#009E73'),
                             ('combined','Combined','#D55E00'),('oracle','Oracle','#555555')]:
        ys=[];lo=[];hi=[]
        for n in ns:
            def stat(sample):
                pools=[p[:n] for group in sample for p in group]
                return sum(min(r['err'] for r in p) if key=='oracle' else p[select(p,key)]['err'] for p in pools)/len(pools)
            ys.append(stat(gs)); ci=bootstrap_ci(gs,stat,n=500);lo.append(ci[0]);hi.append(ci[1])
        ax.plot(ns,ys,'o--' if key=='oracle' else 'o-',label=label,color=color,linewidth=1.8)
        if key=='combined': ax.fill_between(ns,lo,hi,color=color,alpha=.12)
    ax.set(xlabel='Number of candidates (greedy + samples)',ylabel='Mean event error (lower is better)',
           title='Actual rokot candidates: validation systems',xticks=ns)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(alpha=.2);ax.legend(frameon=False)
    fig.savefig(dest/'best_of_n.png',dpi=180)
    plt.close(fig)


if __name__=='__main__':
    main(sys.argv[1])
