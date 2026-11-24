"""Validate original external partition names from pinned shard paths."""
import re
from pathlib import PurePosixPath
def split_from_shard(shard):
    p=PurePosixPath(shard)
    if p.is_absolute() or ".." in p.parts or ":" in shard:
        raise ValueError("Unsafe shard path")
    m=re.fullmatch(r"(train|val|test)-\d+-of-\d+\.parquet",p.name)
    if not m:raise ValueError("Unknown dataset shard naming")
    return m.group(1)
