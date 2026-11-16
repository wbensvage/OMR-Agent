"""Run directories: runs/<exp>/<YYYYmmdd-HHMMSS>_<gitsha>/ with a config snapshot, results and log."""
from __future__ import annotations

import datetime as dt
import json
import hashlib
import importlib.metadata
import platform
import shutil
import math
import subprocess
from pathlib import Path

import yaml

from omr_agent.config import REPO_ROOT, paths


def git_sha() -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                             text=True).stdout.strip() or "nogit"
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "configs", "scripts"], cwd=REPO_ROOT,
                               capture_output=True, text=True).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except OSError:
        return "nogit"


def new_run(exp_name: str, cfg: dict) -> Path:
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    d = Path(paths()["runs_root"]) / exp_name / f"{ts}_{git_sha()}"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "config.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
    # The checkout may be uncommitted: preserve executable sources, not just a dirty SHA.
    hashes = {}
    for folder in ("src", "configs", "scripts"):
        for source in sorted((REPO_ROOT / folder).rglob("*")):
            if source.is_file() and source.suffix in (".py", ".yaml", ".fmt", ".txt"):
                rel = source.relative_to(REPO_ROOT)
                target = d / "snapshot" / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                hashes[rel.as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    for source in [REPO_ROOT / "splits/romantic.json", REPO_ROOT / "records/experiments.md",
                   Path(paths()["pairs_romantic"]) / "manifest.jsonl",
                   Path(paths().get("real_subset", "missing")),
                   Path(paths().get("rokot_subset", "missing")),
                   *[Path(paths()['weights_root'])/name/'SHA256.json' for name in ('copista','homr','rokot')]]:
        if source.exists():
            target = d / "snapshot" / (source.parent.name + "_" + source.name)
            shutil.copyfile(source, target)
            hashes[str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    for value in [*paths()["abc2xml"].values(), paths()["abcm2ps"], paths().get("xml2abc", "missing")]:
        source = Path(value)
        if source.exists():
            hashes[str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    external = {}
    for name in ('copisteria', 'homr'):
        repo = Path(paths().get('external_root', 'missing'))/name
        if (repo/'.git').exists():
            sha = subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],capture_output=True,text=True)
            diff = subprocess.run(['git','-C',str(repo),'diff','--stat'],capture_output=True,text=True)
            external[name] = {'sha':sha.stdout.strip(),'diff_stat':diff.stdout.strip()}
    write_json(d / "provenance.json", {"python": platform.python_version(),
               "platform": platform.platform(), "git": git_sha(), "sha256": hashes,"external":external,
               "packages": {x.metadata["Name"]: x.version for x in importlib.metadata.distributions()}})
    return d


def write_json(path: Path, obj) -> None:
    def finite(value):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {k: finite(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [finite(v) for v in value]
        return value
    with open(path, "w", encoding="utf-8") as f:
        json.dump(finite(obj), f, ensure_ascii=False, indent=1, default=str, allow_nan=False)
