import collections
import json
from pathlib import Path
import sys

from omr_agent.eval.metrics import bootstrap_ci
from omr_agent.utils.runs import write_json


def main(folder):
    root=Path(folder)
    rows=[json.loads(s) for s in (root/'rows.jsonl').read_text(encoding='utf8').splitlines()]
    metrics={}
    for split in ('dev','val'):
        groups=collections.defaultdict(list)
        for r in rows:
            if r.get('split')==split and 'skip' not in r: groups[r['work']].append(r)
        def rate(gs):
            flat=[r for g in gs for r in g]
            expected=sum(r['boundary_ties_expected'] for r in flat)
            return sum(r['boundary_ties_recovered'] for r in flat)/expected if expected else float('nan')
        gs=list(groups.values())
        metrics[split]={'recovery':rate(gs),'work_bootstrap_ci95':bootstrap_ci(gs,rate,n=500)}
    write_json(root/'boundary_tie_audit.json',metrics)
    print(root/'boundary_tie_audit.json')


if __name__=='__main__':
    main(sys.argv[1])
