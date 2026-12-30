"""Golden Horizon 60:30:10 SaaS design system, CivicPulse brand identity, and imagery."""

from __future__ import annotations

GOLDEN_HORIZON_PALETTE: dict[str, str] = {
    # 60% Main Background & Light Surfaces
    "main_bg": "#F7F4E8",
    "secondary_bg": "#EFEAD9",
    "card_surface": "#FFFDF5",
    # 30% Charcoal, Stone & Borders
    "dark_charcoal": "#292923",
    "warm_grey": "#77746B",
    "border": "#DAD5C7",
    # 10% Golden Horizon Accents
    "gold": "#D6A63A",
    "deep_gold": "#A77C1D",
    "pale_sunshine": "#F4D878",
    # Compatibility aliases used across charts/tests
    "ivory": "#F7F4E8",
    "sunshine": "#F4D878",
    "cream": "#EFEAD9",
    "warm_grey_border": "#DAD5C7",
    "stone_grey": "#77746B",
    "charcoal": "#77746B",
    "deep_charcoal": "#292923",
    "golden_yellow": "#D6A63A",
    "golden_amber": "#A77C1D",
    "soft_gold": "#F4D878",
}

# Custom minimal geometric SVG mark: concentric broadband signal wave + core hub node.
CIVICPULSE_LOGO_SVG: str = """
<svg width="34" height="34" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="1.5" y="1.5" width="33" height="33" rx="9" fill="#292923" stroke="#D6A63A" stroke-width="1.5"/>
  <path d="M9.5 18C9.5 13.3056 13.3056 9.5 18 9.5C20.98 9.5 23.602 11.033 25.12 13.35" stroke="#F4D878" stroke-width="2.1" stroke-linecap="round"/>
  <path d="M26.5 18C26.5 22.6944 22.6944 26.5 18 26.5C15.02 26.5 12.398 24.967 10.88 22.65" stroke="#D6A63A" stroke-width="2.1" stroke-linecap="round"/>
  <circle cx="18" cy="18" r="3.4" fill="#D6A63A"/>
  <circle cx="25.2" cy="13.5" r="1.7" fill="#FFFDF5"/>
  <circle cx="10.8" cy="22.5" r="1.7" fill="#FFFDF5"/>
</svg>
""".strip()

# Authentic, HTTP-verified Unsplash network/infrastructure imagery URLs.
UNSPLASH_NETWORK_IMAGES: dict[str, dict[str, str]] = {
    "hero_infrastructure": {
        "url": "https://images.unsplash.com/photo-1558494949-ef010cbdcc31?auto=format&fit=crop&w=1400&q=75",
        "alt": "Broadband server racks and optical patch cabling infrastructure",
        "caption": "Core Network Infrastructure · Tarang Broadband Operations",
    },
    "fiber_cabling": {
        "url": "https://images.unsplash.com/photo-1544197150-b99a580bb7a8?auto=format&fit=crop&w=900&q=75",
        "alt": "Optical patch cables in a broadband distribution switch",
        "caption": "Distribution Switching & Access Links",
    },
    "regional_connectivity": {
        "url": "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=900&q=75",
        "alt": "Regional telecommunications connectivity nodes",
        "caption": "Kochi · Thrissur · Alappuzha Coverage",
    },
}


def build_golden_horizon_css() -> str:
    """Return full SaaS stylesheet following LogicVeda layout hierarchy in Golden Horizon."""
    p = GOLDEN_HORIZON_PALETTE
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

:root {{
    --gh-bg: {p['main_bg']};
    --gh-bg-2: {p['secondary_bg']};
    --gh-card: {p['card_surface']};
    --gh-ink: {p['dark_charcoal']};
    --gh-muted: {p['warm_grey']};
    --gh-border: {p['border']};
    --gh-gold: {p['gold']};
    --gh-deep-gold: {p['deep_gold']};
    --gh-sunshine: {p['pale_sunshine']};
    --gh-shadow-sm: 0 2px 8px rgba(41, 41, 35, 0.05);
    --gh-shadow-md: 0 8px 24px rgba(41, 41, 35, 0.07);
    --gh-shadow-gold: 0 10px 26px rgba(167, 124, 29, 0.16);
}}

html, body, [class*="css"], .stApp {{
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    color: var(--gh-ink);
}}

/* Remove default Streamlit noisy chrome while keeping sidebar toggle functional */
#MainMenu, footer {{
    visibility: hidden;
    height: 0;
}}
header[data-testid="stHeader"] {{
    background: rgba(247, 244, 232, 0.72) !important;
    backdrop-filter: blur(8px);
    border-bottom: 1px solid rgba(218, 213, 199, 0.65);
    height: 3.1rem;
}}
[data-testid="stToolbar"] {{
    right: 0.75rem;
}}
[data-testid="stAppDeployButton"] {{
    display: none !important;
}}

/* 60% Main Background with layered warm sunshine glow + ultra-light network dot pattern */
.stApp {{
    background-color: var(--gh-bg);
    background-image:
        radial-gradient(circle at 14% 6%, rgba(244, 216, 120, 0.28) 0%, transparent 42%),
        radial-gradient(circle at 86% 18%, rgba(239, 234, 217, 0.85) 0%, transparent 48%),
        radial-gradient(rgba(167, 124, 29, 0.075) 1px, transparent 1px);
    background-size: 140% 140%, 140% 140%, 26px 26px;
    animation: ghAmbientDrift 28s ease-in-out infinite;
}}

@keyframes ghAmbientDrift {{
    0% {{ background-position: 0% 0%, 100% 0%, 0 0; }}
    50% {{ background-position: 35% 15%, 65% 25%, 13px 13px; }}
    100% {{ background-position: 0% 0%, 100% 0%, 0 0; }}
}}

@keyframes ghViewFadeSlide {{
    from {{
        opacity: 0;
        transform: translateY(10px);
    }}
    to {{
        opacity: 1;
        transform: translateY(0);
    }}
}}

.block-container {{
    padding-top: 3.55rem !important;
    padding-bottom: 2.25rem !important;
    padding-left: 1.9rem !important;
    padding-right: 1.9rem !important;
    max-width: 1440px;
}}

/* ============================================================================
   SIDEBAR: LogicVeda-style full-height navigation rail in Golden Horizon
   ============================================================================ */
section[data-testid="stSidebar"] {{
    background-color: var(--gh-bg-2) !important;
    border-right: 1px solid var(--gh-border) !important;
    box-shadow: 4px 0 20px rgba(41, 41, 35, 0.06);
    transition: transform 0.30s cubic-bezier(0.22, 1, 0.36, 1),
                width 0.30s cubic-bezier(0.22, 1, 0.36, 1),
                box-shadow 0.25s ease !important;
}}

section[data-testid="stSidebar"][aria-expanded="true"] {{
    min-width: 252px !important;
    max-width: 268px !important;
}}

section[data-testid="stSidebar"] > div:first-child {{
    padding: 0.85rem 0.9rem 1rem 0.9rem;
}}

/* Sidebar collapse & expand toggle buttons */
button[data-testid="stSidebarCollapseButton"],
button[data-testid="baseButton-headerNoPadding"],
[data-testid="stSidebarCollapsedControl"] button {{
    color: var(--gh-ink) !important;
    background-color: var(--gh-card) !important;
    border: 1px solid var(--gh-border) !important;
    border-radius: 8px !important;
    transition: background-color 0.2s ease, border-color 0.2s ease, transform 0.2s ease !important;
}}

button[data-testid="stSidebarCollapseButton"]:hover,
[data-testid="stSidebarCollapsedControl"] button:hover {{
    background-color: var(--gh-sunshine) !important;
    border-color: var(--gh-gold) !important;
}}

/* Brand Header inside Sidebar */
.gh-brand-header {{
    display: flex;
    align-items: center;
    gap: 0.68rem;
    padding: 0.25rem 0.2rem 0.85rem 0.2rem;
    margin-bottom: 0.65rem;
    border-bottom: 1px solid var(--gh-border);
}}

.gh-brand-title {{
    font-size: 1.18rem;
    font-weight: 800;
    color: var(--gh-ink);
    letter-spacing: -0.02em;
    line-height: 1.1;
}}

.gh-brand-sub {{
    font-size: 0.68rem;
    font-weight: 600;
    color: var(--gh-muted);
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-top: 0.14rem;
}}

.gh-nav-group-label {{
    font-size: 0.69rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--gh-muted);
    padding: 0.25rem 0.55rem 0.45rem 0.55rem;
}}

/* LogicVeda-style full-width rounded pill nav buttons */
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
    gap: 0.22rem !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] {{
    margin-bottom: 0.08rem !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button {{
    width: 100% !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
    text-align: left !important;
    padding: 0.54rem 0.82rem !important;
    border-radius: 10px !important;
    font-size: 0.89rem !important;
    font-weight: 600 !important;
    box-shadow: none !important;
    transition: background-color 0.20s ease,
                border-color 0.20s ease,
                transform 0.20s cubic-bezier(0.22, 1, 0.36, 1),
                box-shadow 0.20s ease !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button > div,
section[data-testid="stSidebar"] div[data-testid="stButton"] > button > span {{
    width: 100% !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
    gap: 0.55rem !important;
    text-align: left !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button p {{
    margin: 0 !important;
    text-align: left !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"] {{
    background-color: transparent !important;
    color: var(--gh-ink) !important;
    border: 1px solid transparent !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"]:hover {{
    background-color: rgba(255, 253, 245, 0.85) !important;
    border-color: var(--gh-border) !important;
    transform: translateX(3px);
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"] {{
    background: linear-gradient(135deg, #E2B74D 0%, #D6A63A 100%) !important;
    color: var(--gh-ink) !important;
    border: 1px solid var(--gh-deep-gold) !important;
    box-shadow: 0 4px 12px rgba(167, 124, 29, 0.22) !important;
    font-weight: 700 !important;
}}

section[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"]:hover {{
    background: linear-gradient(135deg, #EAC35E 0%, #D6A63A 100%) !important;
    transform: translateX(2px);
}}

/* Sidebar compact footer card */
.gh-sidebar-footer {{
    margin-top: 0.75rem;
    padding: 0.72rem 0.78rem;
    background-color: var(--gh-card);
    border: 1px solid var(--gh-border);
    border-left: 3px solid var(--gh-gold);
    border-radius: 10px;
    font-size: 0.75rem;
    color: var(--gh-muted);
    line-height: 1.45;
}}

.gh-sidebar-footer strong {{
    color: var(--gh-ink);
}}

/* ============================================================================
   TOP NAVIGATION BAR (LogicVeda-inspired SaaS workspace bar)
   ============================================================================ */
.gh-topbar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.75rem;
    background-color: var(--gh-card);
    border: 1px solid var(--gh-border);
    border-radius: 12px;
    padding: 0.68rem 1.05rem;
    margin-bottom: 0.9rem;
    box-shadow: var(--gh-shadow-sm);
    animation: ghViewFadeSlide 0.32s cubic-bezier(0.22, 1, 0.36, 1) both;
}}

.gh-topbar-left {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    flex-wrap: wrap;
}}

.gh-crumb {{
    font-size: 0.80rem;
    font-weight: 600;
    color: var(--gh-muted);
}}

.gh-crumb-sep {{
    color: var(--gh-gold);
    margin: 0 0.32rem;
    font-weight: 700;
}}

.gh-topbar-page {{
    font-size: 0.96rem;
    font-weight: 700;
    color: var(--gh-ink);
}}

.gh-topbar-right {{
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex-wrap: wrap;
}}

.gh-status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.36rem;
    padding: 0.28rem 0.65rem;
    border-radius: 999px;
    background-color: var(--gh-bg-2);
    border: 1px solid var(--gh-border);
    font-size: 0.76rem;
    font-weight: 600;
    color: var(--gh-ink);
}}

.gh-status-pill--gold {{
    background-color: rgba(244, 216, 120, 0.45);
    border-color: var(--gh-gold);
}}

.gh-status-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background-color: var(--gh-deep-gold);
    display: inline-block;
}}

.gh-home-link {{
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    padding: 0.26rem 0.65rem;
    border-radius: 999px;
    background-color: var(--gh-bg);
    border: 1px solid var(--gh-border);
    color: var(--gh-ink) !important;
    text-decoration: none !important;
    font-size: 0.76rem;
    font-weight: 600;
    transition: background-color 0.18s ease, border-color 0.18s ease, transform 0.18s ease;
}}

.gh-home-link:hover {{
    background-color: var(--gh-sunshine);
    border-color: var(--gh-gold);
    transform: translateY(-1px);
}}

/* ============================================================================
   HERO HEADER CARD WITH VERIFIED INFRASTRUCTURE PHOTOGRAPHY
   ============================================================================ */
.gh-hero {{
    position: relative;
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid var(--gh-border);
    background-color: var(--gh-card);
    box-shadow: var(--gh-shadow-md);
    margin-bottom: 0.95rem;
    animation: ghViewFadeSlide 0.38s cubic-bezier(0.22, 1, 0.36, 1) both;
}}

.gh-hero-media {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.26;
    filter: sepia(34%) saturate(85%) contrast(1.04);
    pointer-events: none;
}}

.gh-hero-overlay {{
    position: relative;
    z-index: 1;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    flex-wrap: wrap;
    gap: 0.9rem;
    padding: 1.15rem 1.35rem;
    background: linear-gradient(
        100deg,
        rgba(255, 253, 245, 0.95) 0%,
        rgba(247, 244, 232, 0.84) 55%,
        rgba(244, 216, 120, 0.22) 100%
    );
}}

.gh-hero-title {{
    margin: 0 0 0.22rem 0;
    font-size: 1.48rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--gh-ink);
}}

.gh-hero-sub {{
    margin: 0;
    font-size: 0.90rem;
    color: var(--gh-muted);
}}

.gh-hero-datechip {{
    background-color: var(--gh-bg);
    border: 1px solid var(--gh-border);
    border-radius: 8px;
    padding: 0.42rem 0.78rem;
    font-size: 0.79rem;
    color: var(--gh-ink);
    font-weight: 600;
    white-space: nowrap;
}}

/* ============================================================================
   FILTER BAR & STREAMLIT WIDGET RE-THEMING (NO RED/BLUE DEFAULTS!)
   ============================================================================ */
.gh-filter-label {{
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--gh-muted);
    margin-bottom: 0.35rem;
}}

/* Override default Streamlit red multiselect tags with warm golden chips */
span[data-baseweb="tag"] {{
    background-color: var(--gh-sunshine) !important;
    color: var(--gh-ink) !important;
    border: 1px solid var(--gh-gold) !important;
    border-radius: 6px !important;
    font-size: 0.74rem !important;
    font-weight: 600 !important;
}}

span[data-baseweb="tag"] svg {{
    fill: var(--gh-ink) !important;
}}

/* Input containers & focus highlights */
div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div {{
    background-color: var(--gh-card) !important;
    border-color: var(--gh-border) !important;
    border-radius: 8px !important;
    color: var(--gh-ink) !important;
}}

div[data-baseweb="select"] > div:focus-within,
div[data-baseweb="input"] > div:focus-within {{
    border-color: var(--gh-deep-gold) !important;
    box-shadow: 0 0 0 2px rgba(214, 166, 58, 0.22) !important;
}}

/* Styled alert banners matching Golden Horizon */
div[data-testid="stAlert"] {{
    background-color: var(--gh-card) !important;
    color: var(--gh-ink) !important;
    border: 1px solid var(--gh-border) !important;
    border-left: 4px solid var(--gh-gold) !important;
    border-radius: 10px !important;
    box-shadow: var(--gh-shadow-sm) !important;
}}

div[data-testid="stAlert"] svg {{
    fill: var(--gh-deep-gold) !important;
}}

/* ============================================================================
   KPI CARDS: 5-column responsive SaaS grid with lift + golden border emphasis
   ============================================================================ */
.gh-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.85rem;
    margin: 0.85rem 0 1.15rem 0;
}}

.gh-kpi-card {{
    position: relative;
    background-color: var(--gh-card);
    border: 1px solid var(--gh-border);
    border-top: 3px solid var(--gh-gold);
    border-radius: 12px;
    padding: 0.95rem 1.05rem;
    box-shadow: var(--gh-shadow-sm);
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1),
                border-color 0.24s ease,
                box-shadow 0.24s ease;
    animation: ghViewFadeSlide 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
}}

.gh-kpi-card:nth-child(2) {{ animation-delay: 0.04s; }}
.gh-kpi-card:nth-child(3) {{ animation-delay: 0.08s; }}
.gh-kpi-card:nth-child(4) {{ animation-delay: 0.12s; }}
.gh-kpi-card:nth-child(5) {{ animation-delay: 0.16s; }}

.gh-kpi-card:hover {{
    transform: translateY(-4px);
    border-color: var(--gh-deep-gold);
    box-shadow: var(--gh-shadow-gold);
}}

.gh-kpi-label {{
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--gh-muted);
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 0.38rem;
}}

.gh-kpi-value {{
    font-size: 1.62rem;
    font-weight: 800;
    color: var(--gh-ink);
    letter-spacing: -0.02em;
    line-height: 1.15;
}}

.gh-kpi-note {{
    margin-top: 0.35rem;
    font-size: 0.74rem;
    color: var(--gh-muted);
}}

/* ============================================================================
   PANEL HEADINGS, RANKED TABLE & SCROLL-TRIGGERED SECTION REVEALS
   ============================================================================ */
.gh-panel {{
    background-color: var(--gh-card);
    border: 1px solid var(--gh-border);
    border-radius: 12px;
    padding: 0.95rem 1.1rem;
    margin-bottom: 0.75rem;
    box-shadow: var(--gh-shadow-sm);
    animation: ghViewFadeSlide 0.48s cubic-bezier(0.22, 1, 0.36, 1) both;
}}

@supports (animation-timeline: view()) {{
    .gh-scroll-reveal {{
        animation: ghViewFadeSlide linear both;
        animation-timeline: view();
        animation-range: entry 0% cover 22%;
    }}
}}

.gh-panel-title {{
    font-size: 1.02rem;
    font-weight: 700;
    color: var(--gh-ink);
    margin: 0 0 0.15rem 0;
}}

.gh-panel-sub {{
    font-size: 0.81rem;
    color: var(--gh-muted);
    margin: 0;
}}

.gh-table-wrap {{
    width: 100%;
    overflow-x: auto;
    border-radius: 12px;
    border: 1px solid var(--gh-border);
    background-color: var(--gh-card);
    box-shadow: var(--gh-shadow-sm);
}}

table.gh-ranked-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.86rem;
    color: var(--gh-ink);
}}

table.gh-ranked-table thead th {{
    background-color: var(--gh-bg-2);
    color: var(--gh-ink);
    font-weight: 700;
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    text-align: left;
    padding: 0.68rem 0.78rem;
    border-bottom: 2px solid var(--gh-gold);
    white-space: nowrap;
}}

table.gh-ranked-table tbody td {{
    padding: 0.58rem 0.78rem;
    border-bottom: 1px solid var(--gh-border);
}}

table.gh-ranked-table tbody tr {{
    transition: background-color 0.18s ease;
}}

table.gh-ranked-table tbody tr.gh-top-rank {{
    background-color: rgba(244, 216, 120, 0.24);
}}

table.gh-ranked-table tbody tr.gh-top-rank td:first-child {{
    color: var(--gh-deep-gold);
    font-weight: 800;
}}

table.gh-ranked-table tbody tr:hover {{
    background-color: rgba(214, 166, 58, 0.18);
}}

/* Supporting editorial infrastructure strip with graceful image fallback */
.gh-accent-strip {{
    display: flex;
    align-items: center;
    gap: 1rem;
    background-color: var(--gh-card);
    border: 1px solid var(--gh-border);
    border-left: 4px solid var(--gh-deep-gold);
    border-radius: 12px;
    padding: 0.72rem 1rem;
    margin-top: 0.9rem;
    box-shadow: var(--gh-shadow-sm);
    transition: border-color 0.22s ease, box-shadow 0.22s ease;
}}

.gh-accent-strip:hover {{
    border-color: var(--gh-gold);
    box-shadow: var(--gh-shadow-md);
}}

.gh-accent-strip img {{
    width: 92px;
    height: 60px;
    object-fit: cover;
    border-radius: 8px;
    border: 1px solid var(--gh-border);
    flex-shrink: 0;
}}

/* Main canvas buttons (Reset Filters etc.) */
.stMain .stButton > button {{
    background-color: var(--gh-bg-2) !important;
    color: var(--gh-ink) !important;
    border: 1px solid var(--gh-border) !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 0.82rem !important;
    transition: all 0.18s ease !important;
}}

.stMain .stButton > button:hover {{
    background-color: var(--gh-sunshine) !important;
    border-color: var(--gh-gold) !important;
    transform: translateY(-1px);
}}

/* Responsive Breakpoints (Tablet & Mobile) */
@media (max-width: 1120px) {{
    .gh-kpi-grid {{
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }}
}}

@media (max-width: 768px) {{
    .block-container {{
        padding-left: 0.95rem !important;
        padding-right: 0.95rem !important;
    }}
    .gh-kpi-grid {{
        grid-template-columns: repeat(1, minmax(0, 1fr));
    }}
    .gh-topbar {{
        padding: 0.62rem 0.85rem;
    }}
    .gh-hero-title {{
        font-size: 1.24rem;
    }}
    .gh-accent-strip {{
        flex-direction: column;
        align-items: flex-start;
    }}
}}

@media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
    }}
}}
</style>
"""
