"""Verified Unsplash infrastructure photography and local 3D hero asset for CivicPulse."""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

HERO_GATEWAY_ASSET = Path(__file__).resolve().parent / "assets" / "hero_gateway.jpg"

LANDING_UNSPLASH_IMAGES: dict[str, dict[str, str]] = {
    "fiber_switch": {
        "url": "https://images.unsplash.com/photo-1594915440248-1e419eba6611?auto=format&fit=crop&w=1200&q=80",
        "source_page": "https://unsplash.com/photos/fiber-optic-cables-in-network-switch-eVWWr6nmDf8",
        "alt": "Fiber-optic cables connected to a broadband network switch inside a distribution rack",
        "caption": "Fiber-optic distribution switch links connecting local customer premises",
    },
    "network_wires": {
        "url": "https://images.unsplash.com/photo-1544197150-b99a580bb7a8?auto=format&fit=crop&w=1200&q=80",
        "source_page": "https://unsplash.com/photos/a-close-up-of-a-network-with-wires-connected-to-it-dyUp7WPu5q4",
        "alt": "Close-up of structured Ethernet and patch cabling across network ports",
        "caption": "Regional patch panels routing broadband subscriber traffic",
    },
    "telecom_tower": {
        "url": "https://images.unsplash.com/photo-1633997011021-0254baa23289?auto=format&fit=crop&w=1200&q=80",
        "source_page": "https://unsplash.com/photos/a-man-on-a-lift-working-on-a-cell-phone-tower-pjW5WezrdJk",
        "alt": "Network field technician elevated on a lift inspecting a telecommunications tower",
        "caption": "Field operations and tower maintenance across regional teams",
    },
    "warm_light_cta": {
        "url": "https://images.unsplash.com/photo-1660461340770-fc80a085e49f?auto=format&fit=crop&w=1400&q=80",
        "source_page": "https://unsplash.com/photos/abstract-warm-colors-with-streaks-of-light-gskBnSDkoFY",
        "alt": "Abstract warm golden streaks of light over a soft cream background",
        "caption": "Warm light horizon texture",
    },
}


@lru_cache(maxsize=1)
def get_hero_gateway_src() -> str:
    """Return a base64 data URI for the local 3D hero image, or Unsplash fallback."""
    if HERO_GATEWAY_ASSET.exists():
        encoded = base64.b64encode(HERO_GATEWAY_ASSET.read_bytes()).decode("ascii")
        return f"data:image/jpeg;base64,{encoded}"
    return LANDING_UNSPLASH_IMAGES["network_wires"]["url"]
