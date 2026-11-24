"""Standard-library-only team CLI: python -S scripts/paper_d_team.py --help."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from omr_agent.delivery.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
