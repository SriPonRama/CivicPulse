"""Original hand-drawn doodle and pencil-to-gold sketch SVG illustrations for CivicPulse."""

from __future__ import annotations

from civicpulse.dashboard.styles import CIVICPULSE_LOGO_SVG


def build_brand_logo_svg() -> str:
    """Return the CivicPulse geometric brand mark SVG."""
    return CIVICPULSE_LOGO_SVG


def build_headline_underline_svg() -> str:
    """Return an imperfect hand-drawn double pencil underline for the hero headline."""
    return """
<svg class="cp-underline-svg" viewBox="0 0 280 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path class="cp-draw-path" style="--path-len: 295; --draw-delay: 0.25s;"
        d="M5 15.5C58 8.2 136 6.4 202 10.6C233 12.6 258 11.4 275 8.5"
        stroke="#D6A63A" stroke-width="3.6" stroke-linecap="round"/>
  <path class="cp-draw-path" style="--path-len: 240; --draw-delay: 0.45s;"
        d="M18 20.5C78 14.8 164 13.5 256 16.5"
        stroke="#A77C1D" stroke-width="1.8" stroke-linecap="round" opacity="0.88"/>
</svg>
""".strip()


def build_hero_sketch_svg() -> str:
    """Return minimal perimeter sketch callouts floating gently around the 3D hero scene."""
    return """
<svg class="cp-hero-svg" viewBox="0 0 560 440" fill="none" xmlns="http://www.w3.org/2000/svg"
     role="img" aria-label="Animated hand-drawn service analytics callouts around the 3D CivicPulse scene">
  <!-- Light perimeter sketch curves -->
  <g stroke="#77746B" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="5 5" opacity="0.62">
    <path d="M56 110C48 64 82 32 134 26"/>
    <path d="M474 366C510 342 528 296 520 250"/>
  </g>

  <!-- Progressive golden sketch pointer arcs -->
  <g stroke-linecap="round" stroke-linejoin="round">
    <path class="cp-draw-path cp-doodle-arrow" style="--path-len: 110; --draw-delay: 0.25s;"
          d="M118 46C148 48 176 62 194 84"
          stroke="#D6A63A" stroke-width="2.4"/>
    <path class="cp-draw-path cp-doodle-arrow" style="--path-len: 30; --draw-delay: 0.42s;"
          d="M184 82L195 86L197 74"
          stroke="#D6A63A" stroke-width="2.4"/>

    <path class="cp-draw-path cp-doodle-arrow" style="--path-len: 120; --draw-delay: 0.55s;"
          d="M442 396C478 392 504 374 516 346"
          stroke="#A77C1D" stroke-width="2.2"/>
  </g>

  <!-- Subtle handwritten doodle labels at open corners -->
  <g class="cp-sketch-notes">
    <rect x="18" y="22" width="124" height="26" rx="13" fill="rgba(255, 253, 245, 0.92)" stroke="#D6A63A" stroke-width="1.4"/>
    <text x="80" y="40" text-anchor="middle" class="cp-hand-note" fill="#292923">22 area teams</text>

    <rect x="410" y="384" width="132" height="26" rx="13" fill="rgba(244, 216, 120, 0.94)" stroke="#292923" stroke-width="1.4"/>
    <text x="476" y="402" text-anchor="middle" class="cp-hand-note" fill="#292923">7-day repeat loop</text>
  </g>
</svg>
""".strip()


def build_photo_sketch_overlay_svg(label: str) -> str:
    """Return a light hand-drawn corner doodle & pointer overlay SVG placed atop photos."""
    safe_label = label.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"""
<svg class="cp-photo-sketch-svg" viewBox="0 0 360 220" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path class="cp-draw-path" style="--path-len: 160; --draw-delay: 0.2s;"
        d="M18 46V18H74" stroke="#F4D878" stroke-width="2.4" stroke-linecap="round"/>
  <path class="cp-draw-path" style="--path-len: 140; --draw-delay: 0.35s;"
        d="M276 24C306 26 328 42 334 72" stroke="#D6A63A" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="6 4"/>
  <path class="cp-draw-path cp-doodle-arrow" style="--path-len: 85; --draw-delay: 0.5s;"
        d="M326 66L335 76L343 64" stroke="#F4D878" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="18" y="18" width="152" height="26" rx="13" fill="rgba(255, 253, 245, 0.92)" stroke="#D6A63A" stroke-width="1.3"/>
  <text x="94" y="36" text-anchor="middle" class="cp-hand-note" fill="#292923">{safe_label}</text>
</svg>
""".strip()


def build_why_doodle_svg(kind: str) -> str:
    """Return a compact hand-drawn doodle SVG for 'Why CivicPulse?' cards."""
    paths = {
        "visibility": (
            '<circle class="cp-node-fill" cx="26" cy="24" r="11" fill="#FFFDF5" stroke="#77746B" stroke-width="2.2"/>'
            '<path class="cp-draw-path" style="--path-len: 42;" d="M34 32L45 43" stroke="#D6A63A" stroke-width="2.8" stroke-linecap="round"/>'
            '<path class="cp-draw-path" style="--path-len: 30;" d="M20 24C22 20 29 20 31 24" stroke="#A77C1D" stroke-width="2" stroke-linecap="round"/>'
        ),
        "repeat": (
            '<path class="cp-draw-path" style="--path-len: 105;" d="M38 18C34 12 24 11 18 16C12 21 12 31 18 36C24 41 34 40 39 34" stroke="#77746B" stroke-width="2.2" stroke-linecap="round"/>'
            '<path class="cp-draw-path" style="--path-len: 30;" d="M31 19L40 19L39 11" stroke="#D6A63A" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
            '<circle class="cp-node-fill" cx="26" cy="26" r="4.8" fill="#F4D878" stroke="#292923" stroke-width="1.8"/>'
        ),
        "areas": (
            '<path class="cp-draw-path" style="--path-len: 95;" d="M26 42C26 42 38 30 38 21C38 14.5 32.5 9.5 26 9.5C19.5 9.5 14 14.5 14 21C14 30 26 42 26 42Z" stroke="#77746B" stroke-width="2.2" stroke-linejoin="round"/>'
            '<circle class="cp-node-fill" cx="26" cy="21" r="4.8" fill="#F4D878" stroke="#D6A63A" stroke-width="2.2"/>'
        ),
        "resolution": (
            '<circle cx="26" cy="26" r="14" stroke="#77746B" stroke-width="2.2" stroke-dasharray="4 3"/>'
            '<path class="cp-draw-path" style="--path-len: 50;" d="M26 17V26L33 30" stroke="#D6A63A" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
        ),
        "decisions": (
            '<path class="cp-draw-path" style="--path-len: 75;" d="M12 36L21 26L28 31L40 16" stroke="#D6A63A" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
            '<path class="cp-draw-path" style="--path-len: 28;" d="M33 16H40V23" stroke="#A77C1D" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
            '<circle class="cp-node-fill" cx="21" cy="26" r="3" fill="#FFFDF5" stroke="#292923" stroke-width="1.6"/>'
        ),
    }
    inner = paths.get(kind, paths["visibility"])
    return (
        f'<svg class="cp-mini-doodle" viewBox="0 0 52 52" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f"{inner}</svg>"
    )


def build_journey_connector_svg() -> str:
    """Return the horizontal animated sketch connector across the 4 How-It-Works steps."""
    return """
<svg class="cp-journey-line-svg" viewBox="0 0 960 44" fill="none" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M20 22C160 10 300 34 480 22C660 10 800 32 940 22"
        stroke="#D8D3C5" stroke-width="2" stroke-dasharray="6 6" stroke-linecap="round"/>
  <path class="cp-draw-path" style="--path-len: 980; --draw-delay: 0.1s;"
        d="M20 22C160 10 300 34 480 22C660 10 800 32 940 22"
        stroke="#D6A63A" stroke-width="2.8" stroke-linecap="round"/>
</svg>
""".strip()


def build_feature_doodle_svg(kind: str) -> str:
    """Return sketch-style icon SVGs for the 5 real 'What You Can Explore' capabilities."""
    icons = {
        "ticket-analytics": (
            '<rect x="9" y="14" width="34" height="24" rx="4" stroke="#77746B" stroke-width="2.2"/>'
            '<path class="cp-draw-path" style="--path-len: 50;" d="M16 23H36M16 30H28" stroke="#D6A63A" stroke-width="2.5" stroke-linecap="round"/>'
        ),
        "area-performance": (
            '<path class="cp-draw-path" style="--path-len: 90;" d="M12 38V26M22 38V16M32 38V22M42 38V12" stroke="#D6A63A" stroke-width="3.2" stroke-linecap="round"/>'
            '<path d="M8 38H44" stroke="#77746B" stroke-width="2.2" stroke-linecap="round"/>'
        ),
        "category-analysis": (
            '<circle class="cp-node-fill" cx="18" cy="19" r="6" fill="#EFEAD9" stroke="#77746B" stroke-width="2.2"/>'
            '<circle class="cp-node-fill" cx="35" cy="19" r="6" fill="#F4D878" stroke="#A77C1D" stroke-width="2.2"/>'
            '<rect class="cp-node-fill" x="20" y="29" width="13" height="11" rx="3" fill="#FFFDF5" stroke="#292923" stroke-width="2.2"/>'
        ),
        "daily-trends": (
            '<path class="cp-draw-path" style="--path-len: 88;" d="M9 35C16 34 18 22 25 24C31 26 35 14 43 13" stroke="#D6A63A" stroke-width="2.8" stroke-linecap="round"/>'
            '<path d="M9 39H43" stroke="#77746B" stroke-width="2" stroke-linecap="round"/>'
        ),
        "service-measures": (
            '<path class="cp-draw-path" style="--path-len: 100;" d="M26 9L40 15V25C40 34 33 40 26 43C19 40 12 34 12 25V15L26 9Z" stroke="#77746B" stroke-width="2.2" stroke-linejoin="round"/>'
            '<path class="cp-draw-path" style="--path-len: 32;" d="M19 26L24 31L33 21" stroke="#D6A63A" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/>'
        ),
    }
    inner = icons.get(kind, icons["service-measures"])
    return (
        f'<svg class="cp-mini-doodle" viewBox="0 0 52 52" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f"{inner}</svg>"
    )


def build_svg_registry() -> dict[str, str]:
    """Return every landing-page SVG keyed by slot identifier for safe DOM mounting."""
    return {
        "brand-logo": build_brand_logo_svg(),
        "headline-underline": build_headline_underline_svg(),
        "hero-sketch": build_hero_sketch_svg(),
        "photo-sketch-about": build_photo_sketch_overlay_svg("Optical Fault Trace"),
        "photo-sketch-tower": build_photo_sketch_overlay_svg("22 Area Teams"),
        "journey-connector": build_journey_connector_svg(),
        "why-visibility": build_why_doodle_svg("visibility"),
        "why-repeat": build_why_doodle_svg("repeat"),
        "why-areas": build_why_doodle_svg("areas"),
        "why-resolution": build_why_doodle_svg("resolution"),
        "why-decisions": build_why_doodle_svg("decisions"),
        "feat-ticket-analytics": build_feature_doodle_svg("ticket-analytics"),
        "feat-area-performance": build_feature_doodle_svg("area-performance"),
        "feat-category-analysis": build_feature_doodle_svg("category-analysis"),
        "feat-daily-trends": build_feature_doodle_svg("daily-trends"),
        "feat-service-measures": build_feature_doodle_svg("service-measures"),
    }
