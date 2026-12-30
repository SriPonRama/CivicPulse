"""CivicPulse product landing page package."""

from civicpulse.landing.images import LANDING_UNSPLASH_IMAGES
from civicpulse.landing.page import (
    LANDING_SECTIONS,
    build_landing_page_html,
    render_landing_page,
)

__all__ = [
    "LANDING_SECTIONS",
    "LANDING_UNSPLASH_IMAGES",
    "build_landing_page_html",
    "render_landing_page",
]
