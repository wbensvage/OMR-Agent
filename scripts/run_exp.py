"""Single entry point for experiments:  python scripts/run_exp.py <exp-name-or-yaml> [key=value ...]

Overrides are YAML-parsed, dotted keys allowed (e.g. judge.use_m2ps=false max_pages_per_work=2).
"""
from __future__ import annotations

import importlib
import sys

import yaml

from omr_agent.config import load_exp


def main(argv: list[str]) -> None:
    cfg = load_exp(argv[0])
    for kv in argv[1:]:
        k, v = kv.split("=", 1)
        d = cfg
        *head, last = k.split(".")
        for h in head:
            d = d.setdefault(h, {})
        d[last] = yaml.safe_load(v)
    mod = importlib.import_module(f"omr_agent.exp.{cfg['runner']}")
    run_dir = mod.run(cfg)
    print(run_dir)


if __name__ == "__main__":
    main(sys.argv[1:])
