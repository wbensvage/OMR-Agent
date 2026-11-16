"""Combine completed genuine-output runs without rerunning inference or fitting scores."""
import hashlib
import json
from pathlib import Path
import sys

from omr_agent.exp.e1_syn import _analyse
from omr_agent.utils.runs import new_run,write_json


def main(folders):
    source=[]; rows=[]; seen=set()
    for folder in folders:
        path=Path(folder)/'rows.jsonl'
        source.append({'run':str(Path(folder).resolve()),'rows_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
        for line in path.read_text(encoding='utf8').splitlines():
            r=json.loads(line)
            if 'skip' in r: continue
            key=(r['page'],r['model'])
            if key in seen: raise ValueError('Duplicate page/model observation')
            seen.add(key);rows.append(r)
    dest=new_run('E1_real_audit',{'sources':source,'scope':'all rows + conversion diagnostics; no fitting'})
    metrics={}
    for split in ('dev','val'):
        rs=[r for r in rows if r['split']==split]
        if not rs: continue
        summary={'n':len(rs),'n_pages':len({r['page'] for r in rs}),
                 'missing_outputs':sum(r.get('missing_output',False) for r in rs),
                 'unreadable_after_conversion':sum(r['checks']['parse_fail']>0 for r in rs),
                 'conversion_lossless':sum(r['conversion_drift']==0 for r in rs),
                 'mean_raw_event_error':sum(r['raw_model_error'] for r in rs)/len(rs),
                 'mean_adapted_event_error':sum(r['err'] for r in rs)/len(rs)}
        for name,subset in [('adapted_all',rs),('raw_model_all',[{**r,'err':r['raw_model_error']} for r in rs]),
                            ('conversion_lossless_only',[r for r in rs if r['conversion_drift']==0]),
                            ('omr_ned',[{**r,'err':r['omr_ned']} for r in rs if r['omr_ned'] is not None])]:
            if subset:
                report=_analyse(subset);report.pop('false_alarm',None)
                summary[name]=report
        metrics[split]=summary
    write_json(dest/'metrics.json',metrics)
    (dest/'rows.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    print(dest)


if __name__=='__main__':
    main(sys.argv[1:])
