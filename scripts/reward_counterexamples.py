"""Constructive counterexamples, not a statistical benchmark or fitted reward."""
import json
import subprocess
from pathlib import Path

from omr_agent.abc import text as T,tools,musicxml
from omr_agent.abc.render import abcm2ps_png
from omr_agent.config import REPO_ROOT,paths
from omr_agent.eval.metrics import note_error
from omr_agent.judge.symbolic import SymbolicJudge
from omr_agent.judge.render_compare import symbol_features,symbol_distance
from omr_agent.utils.runs import new_run,write_json


def main():
    root=new_run('C3_reward_counterexamples',{'scope':'constructed examples; no prevalence claim'})
    gold='X:1\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:1\nCDEF | GABc | d4 |\n'
    shifted=T.split(gold)
    body=shifted.body('1')
    for token in reversed([t for t in T.tokens(body) if t.kind=='note']):
        g=token.groups
        note=T.from_diatonic(T.to_diatonic(g['step'],g['oct'])-12)+g['len']+g['tie']
        body=body[:token.start]+note+body[token.end:]
    shifted.set_body('1',body)
    shifted.header=[s.replace('treble','bass') for s in shifted.header]
    examples={'gold':gold,'all_rests':gold.replace('CDEF | GABc | d4 |','z4 | z4 | z4 |'),
              'wrong_clef_same_staff_positions':T.serialize(shifted)}
    gv=musicxml.parse(tools.abc2xml(gold).output)
    images=[]; rows={}
    for name,abc in examples.items():
        report=SymbolicJudge().judge(abc)
        image=root/name/f'{name}.png'
        abcm2ps_png(abc,root/name,image)
        images.append({'id':name,'image':str(image)})
        rows[name]={'abc':abc,'score':report.score,'checks':report.checks,
                    'event_error':note_error(report.artifacts['view'],gv)}
    manifest=root/'images.jsonl'
    manifest.write_text(''.join(json.dumps(r)+'\n' for r in images),encoding='utf8')
    p=paths()
    cmd=[p['model_envs']['copista'],'-X','utf8',str(REPO_ROOT/'scripts/model_workers/copista_worker.py'),
         '--repo',str(Path(p['external_root'])/'copisteria'),'--weights',str(Path(p['weights_root'])/'copista'),
         '--manifest',str(manifest),'--out',str(root/'detections'),'--size','28m','--features-only']
    with (root/'detector.log').open('w',encoding='utf8') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,cwd=REPO_ROOT)
    def features(name):
        return symbol_features(json.loads((root/'detections'/f'{name}.detections.json').read_text(encoding='utf8')))
    for name in rows:
        rows[name]['visual_distance']=symbol_distance(features('gold'),features(name))
    write_json(root/'metrics.json',rows)
    print(root)


if __name__=='__main__':
    main()
