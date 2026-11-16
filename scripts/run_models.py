"""Launch isolated model subprocesses. No model dependency is imported by main package."""
import subprocess
import sys
from pathlib import Path

from omr_agent.config import paths, load_yaml, REPO_ROOT


def main():
    name=sys.argv[1]
    cfg=load_yaml(REPO_ROOT/'configs/models'/f'{name}.yaml')
    p=paths()
    if name=='homr':
        cmd=[p['model_envs'][name],'-X','utf8',str(REPO_ROOT/cfg['worker']),
             '--weights',str(Path(p['weights_root'])/'homr'),'--manifest',p['real_subset'],
             '--out',str(Path(p['real_predictions'])/'homr_cpu')]
        subprocess.run(cmd,check=True,cwd=REPO_ROOT)
        return
    if name=='rokot':
        raise ValueError('Rokot reads systems; use python scripts/run_exp.py E3 for the frozen sampling experiment')
    for size in cfg['sizes']:
        cmd=[p['model_envs'][name],'-X','utf8',str(REPO_ROOT/cfg['worker']),
             '--repo',str(Path(p['external_root'])/cfg['repo_subdir']),
             '--weights',str(Path(p['weights_root'])/cfg['weights_subdir']),
             '--manifest',p['real_subset'],
             '--out',str(Path(p['real_predictions'])/f'{name}_{size}'), '--size',size]
        subprocess.run(cmd,check=True,cwd=REPO_ROOT)


if __name__=='__main__':
    main()
