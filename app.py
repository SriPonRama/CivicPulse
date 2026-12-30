"""Root Streamlit entry point for CivicPulse (`streamlit run app.py`).

Defaults to the Golden Horizon product landing page (`/` or `?view=landing`) and
routes directly to the functional analytics dashboard at `?view=dashboard` so
browser refresh, back navigation, and direct dashboard links all work reliably.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from civicpulse.dashboard.app import render_dashboard
from civicpulse.landing.page import render_landing_page


def main() -> None:
    """Route visitors between the default Landing Page and the Analytics Dashboard."""
    raw_view = st.query_params.get("view", "landing")
    active_view = str(raw_view).strip().lower()
    if active_view == "dashboard":
        render_dashboard()
    else:
        render_landing_page(dashboard_href="?view=dashboard")


if __name__ == "__main__":
    main()
