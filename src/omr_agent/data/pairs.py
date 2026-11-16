from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from omr_agent.config import paths


@dataclass(frozen=True)
class Page:
    pair_id: str
    page: int
    work_key: str
    abc_path: Path
    pdf_path: Path
    source_sha256: str


def load_pages() -> list[Page]:
    root = Path(paths()["pairs_romantic"])
    out = []
    for line in (root / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["status"] != "ok":
            continue
        # Collection is deliberately excluded: identical composer/work names cannot leak
        # across collections. Variations and pages always share their parent work's split.
        work = f'{row["composer"]}/{row["work"]}'
        for page in row["pages"]:
            if page["ok"]:
                out.append(Page(row["pair_id"], page["page"], work,
                                root / page["abc"], root / page["pdf"], row["source_sha256"]))
    return out


def work_split(work: str) -> str:
    manifest = Path(paths()["splits_root"]) / "romantic.json"
    if not manifest.exists():
        raise FileNotFoundError("Freeze work splits first: python scripts/freeze_splits.py")
    return json.loads(manifest.read_text(encoding="utf-8"))["works"][work]


def freeze_splits() -> Path:
    dest = Path(paths()["splits_root"]) / "romantic.json"
    works = sorted({p.work_key for p in load_pages()},
                   key=lambda w: hashlib.sha256(("20261113:" + w).encode()).hexdigest())
    n = len(works)
    # Fixed 60/20/20 split by whole work; test is never read by Phase 1.
    assignments = {w: "dev" if i < int(.6*n) else "val" if i < int(.8*n) else "test"
                   for i, w in enumerate(works)}
    payload = {"seed": 20261113, "unit": "composer/work", "works": assignments}
    if dest.exists():
        if json.loads(dest.read_text(encoding="utf-8")) != payload:
            raise ValueError("Existing frozen splits differ; explicit versioning required")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest
