"""Correct cross-staff duration bookkeeping; reuse unchanged tool results.

This is a bug correction, not weight fitting. Preserve original rows/run. The only
changed check is bar_dur. Other checks and original event error are reused verbatim.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

from omr_agent.abc import tools, musicxml
from omr_agent.exp.e1_syn import _analyse
from omr_agent.judge.symbolic import DEFAULT_WEIGHTS
from omr_agent.utils.runs import new_run, write_json


def job(row):
    result = tools.abc2xml(row['abc'])
    if not result.ok:
        return row
    view = musicxml.parse(result.output)
    count = 0
    details = []
    for (part, voice, m), duration in view.voice_bar_dur.items():
        expected = view.bar_expected.get(m)
        if expected is not None and m not in (1, view.n_measures) and duration and duration != expected:
            count += 1
            details.append(f'm{m} part-start-staff{part} v{voice}: {duration} vs {expected}')
    # Reconstruct exactly the denominator used by the original judge.
    from omr_agent.abc import text as T
    doc = T.split(row['abc'])
    nb = max([T.bar_count(doc.body(v)) for v in doc.voices] + [1])
    row['original_score'] = row['score']
    row['original_bar_dur'] = row['checks']['bar_dur']
    row['checks']['bar_dur'] = count
    row['details']['bar_dur'] = details[:5]
    row['score'] = sum(DEFAULT_WEIGHTS[k]*(value if k == 'parse_fail' else value/nb)
                       for k,value in row['checks'].items())
    return row


def main(source):
    source = Path(source)
    cfg = json.loads((source/'provenance.json').read_text(encoding='utf8'))
    dest = new_run('E1_syn_crossstaff_fix', {'source_run': str(source.resolve()),
                  'change': 'voice duration grouped by part/voice across staves; weights unchanged',
                  'original_provenance': cfg})
    rows = [json.loads(s) for s in (source/'rows.jsonl').read_text(encoding='utf8').splitlines()]
    out = []
    with (dest/'rows.jsonl').open('w',encoding='utf8') as f, Pool(12) as pool:
        for i,r in enumerate(pool.imap_unordered(job, rows)):
            out.append(r)
            f.write(json.dumps(r,ensure_ascii=False)+'\n')
            if (i+1)%500 == 0:
                print(f'{i+1}/{len(rows)}',flush=True)
    metrics = {s:_analyse([r for r in out if r['split']==s]) for s in ('dev','val')}
    metrics['changed_rows'] = sum(r.get('original_score',r['score']) != r['score'] for r in out)
    write_json(dest/'metrics.json', metrics)
    print(dest)


if __name__ == '__main__':
    main(sys.argv[1])
