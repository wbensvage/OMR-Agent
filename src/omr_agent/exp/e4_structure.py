"""R51 structural feasibility: invisible-rest duration recovery and visible-event abstention."""
import collections
import json
import random
from multiprocessing import Pool

from omr_agent.abc import text as T,tools,musicxml
from omr_agent.data.pairs import load_pages,work_split
from omr_agent.eval.metrics import note_error
from omr_agent.rules.repairs import filler
from omr_agent.utils.runs import new_run,write_json


def _job(page):
    abc=page.abc_path.read_text(encoding='utf8')
    variants=[('clean',abc)]
    eligible=[r for r in filler.inspect(abc) if r['before']==r['after']]
    # Do not conflate pre-existing reference violations with injected recovery.
    if eligible and not filler.check(abc):
        target=eligible[0]
        suffix=filler.spell(filler.length(target['before'][1:])/2)
        if suffix is not None:
            for kind,letter in (('invisible_duration','x'),('visible_rest_control','z')):
                doc=T.split(abc); v=target['voice']; b=doc.body(v)
                doc.set_body(v,b[:target['start']]+letter+suffix+b[target['end']:])
                variants.append((kind,T.serialize(doc)))
    gold=tools.abc2xml(abc)
    if not gold.ok:
        return [{'skip':'unreadable_reference','page':f'{page.pair_id}/{page.page}'}]
    gv=musicxml.parse(gold.output)
    rows=[]
    for kind,candidate in variants:
        fixed,log=filler.repair(candidate)
        rr=tools.abc2xml(fixed)
        rows.append({'page':f'{page.pair_id}/{page.page}','work':page.work_key,
                     'split':work_split(page.work_key),'kind':kind,
                     'violations_before':len(filler.check(candidate)),
                     'violations_after':len(filler.check(fixed)),
                     'exact_recovery':fixed==abc,'unchanged':fixed==candidate,
                     'event_damage':note_error(musicxml.parse(rr.output) if rr.ok else None,gv),
                     'candidate':candidate,'repaired':fixed,'log':log,
                     'idempotent':filler.repair(fixed)[0]==fixed})
    return rows


def run(cfg):
    dest=new_run(cfg['name'],cfg)
    works=collections.defaultdict(list)
    for p in load_pages():
        if work_split(p.work_key) in cfg['splits'] and p.work_key not in cfg['exclude_works']:
            works[p.work_key].append(p)
    rng=random.Random(cfg['seed']); chosen=[]
    for w,ps in sorted(works.items()):
        rng.shuffle(ps); chosen.extend(ps[:cfg['max_pages_per_work']])
    rows=[]
    with (dest/'rows.jsonl').open('w',encoding='utf8') as f,Pool(cfg['workers']) as pool:
        for rs in pool.imap_unordered(_job,chosen):
            for r in rs:
                rows.append(r); f.write(json.dumps(r,ensure_ascii=False)+'\n')
            f.flush()
    metrics={'scope':'R51 single-x bar, visible agreeing peers, both readers preserve pitched events',
             'skipped':[r for r in rows if 'skip' in r]}
    for split in cfg['splits']:
        summary={}
        for kind in ('clean','invisible_duration','visible_rest_control'):
            rs=[r for r in rows if r.get('split')==split and r['kind']==kind]
            if not rs: continue
            summary[kind]={'n':len(rs),'works':len({r['work'] for r in rs}),
                           'exact_recovery':sum(r['exact_recovery'] for r in rs)/len(rs),
                           'unchanged':sum(r['unchanged'] for r in rs)/len(rs),
                           'pitched_event_damage':sum(r['event_damage']>0 for r in rs)/len(rs),
                           'violations_before':sum(r['violations_before'] for r in rs),
                           'violations_after':sum(r['violations_after'] for r in rs),
                           'idempotence_failures':sum(not r['idempotent'] for r in rs)}
        metrics[split]=summary
    write_json(dest/'metrics.json',metrics)
    return dest
