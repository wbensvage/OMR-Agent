"""Config loading. All paths come from configs/paths.yaml; experiment configs live in configs/exp/."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def _resolve(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _resolve(x) for k, x in v.items()}
    if isinstance(v, str) and not Path(v).is_absolute() and ("/" in v or "\\" in v):
        return str((REPO_ROOT / v).resolve())
    return v


def load_yaml(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def paths() -> dict:
    values = load_yaml(REPO_ROOT / "configs" / "paths.yaml")
    local = REPO_ROOT / "configs" / "paths.local.yaml"
    if local.exists():
        # Nested overrides retain other model environments / converter versions.
        def merge(base, overrides):
            for key, value in overrides.items():
                if isinstance(value, dict) and isinstance(base.get(key), dict):
                    merge(base[key], value)
                else:
                    base[key] = value
        merge(values, load_yaml(local))
    return {k: _resolve(v) if isinstance(v, dict) else str((REPO_ROOT / v).resolve())
            if k != "abcm2ps" or "/" in v or "\\" in v else v
            for k, v in values.items()}


def load_exp(name_or_path: str) -> dict:
    p = Path(name_or_path)
    if not p.exists():
        p = REPO_ROOT / "configs" / "exp" / f"{name_or_path}.yaml"
    cfg = load_yaml(p)
    cfg.setdefault("name", p.stem)
    if "judge_profile" in cfg:
        profile = load_yaml(REPO_ROOT / 'configs/judge' / f"{cfg['judge_profile']}.yaml")
        cfg['judge'] = dict(profile, **cfg.get('judge', {}))
    return cfg
