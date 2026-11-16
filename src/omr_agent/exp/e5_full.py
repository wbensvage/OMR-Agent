"""Negative control: can standalone completed page labels reconstruct a whole score?

No undo metadata is provided to stitch. Full source is used only for evaluation.
Quantifies lost boundary tie information, rather than treating header recovery as
proof that all cross-page errors are solved.
"""
import collections
import json
from multiprocessing import Pool
from pathlib import Path

from omr_agent.config import paths
from omr_agent.data.pairs import load_pages,work_split
from omr_agent.agent.stitch import stitch
from omr_agent.abc import tools,musicxml
from omr_agent.eval.metrics import note_error
from omr_agent.utils.runs import new_run,write_json


def _job(args):
    row,pages=args
    result={'pair_id':row['pair_id'],'work':pages[0].work_key,'split':work_split(pages[0].work_key)}
    texts=[p.abc_path.read_text(encoding='utf8') for p in sorted(pages,key=lambda p:p.page)]
    joined,log=stitch(texts)
    source=(Path(paths()['full_abc_romantic'])/row['source_abc']).read_text(encoding='utf8')
    g,p=tools.abc2xml(source),tools.abc2xml(joined)
    if not g.ok or not p.ok:
        return {**result,'skip':'unreadable_source_or_join','source_ok':g.ok,'joined_ok':p.ok}
    gv,pv=musicxml.parse(g.output),musicxml.parse(p.output)
    expected=recovered=0
    for page in row['pages'][1:]:
        boundary=page['measure_start']
        for ev,n in gv.notes.items():
            if ev.measure!=boundary-1 or 'start' not in ev.ties: continue
            ends=[(other,num) for other,num in gv.notes.items()
                  if other.measure==boundary and other.onset==0 and other.staff==ev.staff
                  and other.midi==ev.midi and 'stop' in other.ties]
            if ends:
                expected+=n
                if pv.notes[ev]>=n and any(pv.notes[other]>=num for other,num in ends):
                    recovered+=n
    return {**result,'event_error':note_error(pv,gv),'source_measures':gv.n_measures,
            'joined_measures':pv.n_measures,'boundary_ties_expected':expected,
            'boundary_ties_recovered':recovered,'log':log,'joined_abc':joined}


def run(cfg):
    dest=new_run(cfg['name'],cfg)
    units=collections.defaultdict(list)
    for p in load_pages():
        if work_split(p.work_key) in cfg['splits'] and p.work_key not in cfg['exclude_works']:
            units[p.pair_id].append(p)
    manifest=[json.loads(s) for s in (Path(paths()['pairs_romantic'])/'manifest.jsonl').read_text(encoding='utf8').splitlines()]
    jobs=[(r,units[r['pair_id']]) for r in manifest if len(units[r['pair_id']])>1]
    rows=[]
    with (dest/'rows.jsonl').open('w',encoding='utf8') as f,Pool(cfg['workers']) as pool:
        for r in pool.imap_unordered(_job,jobs):
            rows.append(r);f.write(json.dumps(r,ensure_ascii=False)+'\n');f.flush()
    metrics={'scope':'join completed standalone page labels without undo oracle',
             'skipped':[r for r in rows if 'skip' in r]}
    for split in cfg['splits']:
        rs=[r for r in rows if r.get('split')==split and 'skip' not in r]
        expected=sum(r['boundary_ties_expected'] for r in rs)
        recovered=sum(r['boundary_ties_recovered'] for r in rs)
        metrics[split]={'n_sections':len(rs),'works':len({r['work'] for r in rs}),
                        'exact_event_match':sum(r['event_error']==0 for r in rs)/len(rs),
                        'mean_event_error':sum(r['event_error'] for r in rs)/len(rs),
                        'measure_count_mismatches':sum(r['source_measures']!=r['joined_measures'] for r in rs),
                        'boundary_ties_expected':expected,'boundary_ties_recovered':recovered,
                        'boundary_tie_recovery':recovered/expected if expected else None}
    write_json(dest/'metrics.json',metrics)
    return dest
