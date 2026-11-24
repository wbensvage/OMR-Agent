"""Validate and convert an explicitly described layout variant."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from omr_agent.data.pdmx_layout_variant import check_svg, convert_svg


def main(argv=None):
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    manifest = json.loads(args.manifest.read_text(encoding="utf8"))
    result = check_svg(
        manifest["svg"], paper_mm=manifest["paper_mm"], engine=manifest["engine"],
        abc_text=Path(manifest["abc"]).read_text(encoding="utf8"),
        planned=manifest["planned"], actual=manifest["actual"],
        page_messages=manifest.get("page_messages", []),
        full_messages=manifest.get("full_messages", []),
    )
    if not result["ok"]:
        raise SystemExit("QA held: " + str(result))
    converted = convert_svg(
        manifest["svg"], manifest["output_pdf"], paper_mm=manifest["paper_mm"],
        engine=manifest["engine"], variant_id=manifest["variant_id"],
    )
    print(json.dumps({"QA": result, "conversion": converted}, default=lambda x: x.item()))


if __name__ == "__main__":
    main()
