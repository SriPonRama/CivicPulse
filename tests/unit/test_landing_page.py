"""Unit and routing tests for the CivicPulse product landing page."""

from __future__ import annotations

import importlib
import re
from pathlib import Path

from streamlit.testing.v1 import AppTest

from civicpulse.landing import (
    LANDING_SECTIONS,
    LANDING_UNSPLASH_IMAGES,
    build_landing_page_html,
)
from civicpulse.landing.images import HERO_GATEWAY_ASSET, get_hero_gateway_src


def test_landing_package_imports_and_images() -> None:
    """Landing package modules import cleanly and use verified direct Unsplash CDN URLs."""
    for mod_name in (
        "civicpulse.landing",
        "civicpulse.landing.images",
        "civicpulse.landing.illustrations",
        "civicpulse.landing.styles",
        "civicpulse.landing.page",
    ):
        assert importlib.import_module(mod_name) is not None

    assert HERO_GATEWAY_ASSET.exists()
    assert get_hero_gateway_src().startswith("data:image/jpeg;base64,")

    assert len(LANDING_UNSPLASH_IMAGES) >= 3
    for key, img in LANDING_UNSPLASH_IMAGES.items():
        assert img["url"].startswith("https://images.unsplash.com/photo-"), f"{key} must use direct CDN URL"
        assert "unsplash.com/photos/" not in img["url"], f"{key} must not treat webpage URL as img src"
        assert img["alt"]


def test_landing_html_sections_doodles_and_honest_contact() -> None:
    """All required sections, sketch animations, Golden Horizon colors, and honest contact exist."""
    html_doc = build_landing_page_html(dashboard_href="?view=dashboard")

    for section_id in LANDING_SECTIONS:
        assert f'id="{section_id}"' in html_doc

    assert "Making Every" in html_doc
    assert "Count." in html_doc
    assert "Explore Dashboard" in html_doc
    assert "Discover How It Works" in html_doc
    assert "Open CivicPulse Dashboard" in html_doc
    assert html_doc.count('href="?view=dashboard"') >= 4

    # Sketch/doodle animation system & seamless 3D hero photo+sketch overlay
    assert "cp-draw-path" in html_doc
    assert "stroke-dasharray" in html_doc
    assert "stroke-dashoffset" in html_doc
    assert "cp-hero-photo-backdrop" in html_doc
    assert "mix-blend-mode: multiply;" in html_doc
    assert 'data-svg="hero-sketch"' in html_doc
    assert 'data-svg="brand-logo"' in html_doc
    assert 'data-svg="photo-sketch-about"' in html_doc
    assert 'data-svg="photo-sketch-tower"' in html_doc
    assert "IntersectionObserver" in html_doc
    assert "prefers-reduced-motion" in html_doc

    # Removed workspace mode pill strip; DOMPurify-safe script & visible reveal defaults
    assert "cp-mode-strip" not in html_doc
    assert "Live KPIs" not in html_doc
    script_start = html_doc.index("<script>") + len("<script>")
    script_end = html_doc.rindex("</script>")
    assert not re.search(r"<[/\w!]", html_doc[script_start:script_end])
    style_start = html_doc.index("<style>") + len("<style>")
    style_end = html_doc.index("</style>")
    assert not re.search(r"<[/\w!]", html_doc[style_start:style_end])
    assert ".cp-reveal {\n    opacity: 1;" in html_doc

    # Golden Horizon palette present; no forbidden theme colors introduced
    assert "#F7F4E8" in html_doc
    assert "#D6A63A" in html_doc
    assert "#292923" in html_doc

    # Honest Phase 1 contact behavior: no invented email/phone/fake send confirmation
    assert "not configured in Phase 1" in html_doc
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", html_doc)


def test_root_app_routes_landing_by_default_and_dashboard_via_query_param() -> None:
    """Default app.py renders Landing Page; ?view=dashboard routes cleanly to real dashboard."""
    app_path = Path(__file__).resolve().parents[2] / "app.py"

    # Default entry route -> Landing Page
    at_landing = AppTest.from_file(str(app_path), default_timeout=20)
    at_landing.run()
    assert not at_landing.exception
    assert len(at_landing.sidebar) == 0  # Sidebar widgets are not rendered on Landing Page

    # Direct dashboard route -> Real Dashboard with centralized KPIs and filters
    at_dash = AppTest.from_file(str(app_path), default_timeout=20)
    at_dash.query_params["view"] = "dashboard"
    at_dash.run()
    assert not at_dash.exception
    assert len(at_dash.sidebar.button) == 6
    assert "Areas ranked by ticket volume" in "\n".join(m.value for m in at_dash.markdown)
