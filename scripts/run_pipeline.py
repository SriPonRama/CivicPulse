"""Single-command CivicPulse pipeline entrypoint (ingestion + SQL dimensions/fact/daily tables)."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from civicpulse.transformation.models import main

import utils.transport
import utils.session
if __name__ == "__main__":
    main()
