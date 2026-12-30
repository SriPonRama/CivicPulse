"""Editorial Golden Horizon styling, doodle draw animations, transparent 3D hero, and responsive rules."""

from __future__ import annotations


def build_landing_css() -> str:
    """Return scoped CSS for the CivicPulse landing page inside Streamlit."""
    return """
<style>
@import url('https://fonts.googleapis.com/css2?family=Caveat:wght@600&family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

/* Isolate edge-to-edge landing viewport cleanly when view == landing */
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
header[data-testid="stHeader"],
#MainMenu,
footer {
    display: none !important;
}

.stApp {
    background-color: #F7F4E8 !important;
}

.block-container {
    padding: 0 !important;
    margin: 0 !important;
    max-width: 100% !important;
}

.cp-landing-root {
    --cp-ivory: #F7F4E8;
    --cp-cream: #FFFDF5;
    --cp-pale: #F3EDCF;
    --cp-ink: #292923;
    --cp-muted: #77746B;
    --cp-stone: #D8D3C5;
    --cp-gold: #D6A63A;
    --cp-deep-gold: #A77C1D;
    --cp-sunshine: #F4D878;
    position: relative;
    width: 100%;
    min-height: 100vh;
    overflow-x: hidden;
    background-color: var(--cp-ivory);
    background-image:
        radial-gradient(circle at 12% 4%, rgba(244, 216, 120, 0.28) 0%, transparent 40%),
        radial-gradient(circle at 90% 24%, rgba(243, 237, 207, 0.85) 0%, transparent 44%),
        radial-gradient(rgba(167, 124, 29, 0.06) 1px, transparent 1px);
    background-size: 100% 100%, 100% 100%, 28px 28px;
    color: var(--cp-ink);
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    line-height: 1.6;
}

.cp-landing-root *,
.cp-landing-root *::before,
.cp-landing-root *::after {
    box-sizing: border-box;
}

.cp-container {
    width: 100%;
    max-width: 1200px;
    margin: 0 auto;
    padding: 0 1.75rem;
}

/* ============================================================================
   STICKY TOP NAVIGATION BAR
   ============================================================================ */
.cp-navbar {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    z-index: 9999;
    padding: 0.9rem 0;
    background: rgba(247, 244, 232, 0.80);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid rgba(216, 211, 197, 0.45);
    transition: background-color 0.26s ease, box-shadow 0.26s ease, border-color 0.26s ease, padding 0.26s ease;
}

.cp-navbar.is-scrolled {
    padding: 0.65rem 0;
    background: rgba(255, 253, 245, 0.95);
    border-bottom-color: var(--cp-stone);
    box-shadow: 0 6px 24px rgba(41, 41, 35, 0.08);
}

.cp-nav-inner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1.25rem;
}

.cp-nav-brand {
    display: inline-flex;
    align-items: center;
    gap: 0.68rem;
    text-decoration: none !important;
    color: var(--cp-ink) !important;
    font-weight: 800;
    font-size: 1.18rem;
    letter-spacing: -0.02em;
}

.cp-svg-slot {
    display: inline-flex;
    align-items: center;
    justify-content: center;
}

.cp-svg-slot--block {
    display: block;
    width: 100%;
}

.cp-nav-links {
    display: flex;
    align-items: center;
    gap: 1.45rem;
}

.cp-nav-link {
    position: relative;
    text-decoration: none !important;
    color: var(--cp-muted) !important;
    font-size: 0.90rem;
    font-weight: 600;
    padding: 0.3rem 0;
    transition: color 0.2s ease;
}

.cp-nav-link::after {
    content: "";
    position: absolute;
    left: 0;
    bottom: -2px;
    width: 100%;
    height: 2px;
    background: var(--cp-gold);
    border-radius: 2px;
    transform: scaleX(0);
    transform-origin: left;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.cp-nav-link:hover,
.cp-nav-link.is-active {
    color: var(--cp-ink) !important;
}

.cp-nav-link:hover::after,
.cp-nav-link.is-active::after {
    transform: scaleX(1);
}

.cp-btn-gold {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    padding: 0.62rem 1.22rem;
    border-radius: 10px;
    background: linear-gradient(135deg, #E5BC52 0%, #D6A63A 100%);
    border: 1px solid var(--cp-deep-gold);
    color: var(--cp-ink) !important;
    text-decoration: none !important;
    font-weight: 700;
    font-size: 0.90rem;
    box-shadow: 0 4px 14px rgba(167, 124, 29, 0.20);
    transition: transform 0.20s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.20s ease, background 0.20s ease;
    cursor: pointer;
}

.cp-btn-gold:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(167, 124, 29, 0.26);
    background: linear-gradient(135deg, #ECC866 0%, #D6A63A 100%);
}

.cp-btn-outline {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    padding: 0.62rem 1.22rem;
    border-radius: 10px;
    background: var(--cp-cream);
    border: 1px solid var(--cp-stone);
    color: var(--cp-ink) !important;
    text-decoration: none !important;
    font-weight: 600;
    font-size: 0.90rem;
    transition: transform 0.20s ease, border-color 0.20s ease, background-color 0.20s ease;
    cursor: pointer;
}

.cp-btn-outline:hover {
    transform: translateY(-2px);
    border-color: var(--cp-gold);
    background-color: var(--cp-pale);
}

.cp-hamburger {
    display: none;
    align-items: center;
    justify-content: center;
    width: 42px;
    height: 42px;
    border-radius: 10px;
    border: 1px solid var(--cp-stone);
    background: var(--cp-cream);
    color: var(--cp-ink);
    cursor: pointer;
}

.cp-mobile-drawer {
    display: none;
    flex-direction: column;
    gap: 0.65rem;
    padding: 0.9rem 1.75rem 1.25rem 1.75rem;
    background: var(--cp-cream);
    border-bottom: 1px solid var(--cp-stone);
    box-shadow: 0 10px 26px rgba(41, 41, 35, 0.10);
}

.cp-mobile-drawer.is-open {
    display: flex;
}

/* ============================================================================
   TYPOGRAPHY & EDITORIAL SECTIONS
   ============================================================================ */
.cp-section {
    padding: 5.0rem 0;
    scroll-margin-top: 72px;
}

.cp-section--cream {
    background-color: var(--cp-cream);
    border-top: 1px solid var(--cp-stone);
    border-bottom: 1px solid var(--cp-stone);
}

.cp-section--pale {
    background-color: var(--cp-pale);
    border-top: 1px solid var(--cp-stone);
    border-bottom: 1px solid var(--cp-stone);
}

.cp-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.76rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: var(--cp-deep-gold);
    margin-bottom: 0.75rem;
}

.cp-h1 {
    font-family: 'Fraunces', Georgia, serif;
    font-size: clamp(2.45rem, 4.7vw, 4.0rem);
    font-weight: 700;
    line-height: 1.07;
    letter-spacing: -0.025em;
    color: var(--cp-ink);
    margin: 0 0 1.25rem 0;
}

.cp-h2 {
    font-family: 'Fraunces', Georgia, serif;
    font-size: clamp(1.85rem, 3.1vw, 2.65rem);
    font-weight: 700;
    line-height: 1.15;
    letter-spacing: -0.02em;
    color: var(--cp-ink);
    margin: 0 0 0.85rem 0;
}

.cp-lead {
    font-size: 1.10rem;
    color: var(--cp-muted);
    max-width: 52ch;
    margin: 0 0 1.8rem 0;
}

.cp-highlight-word {
    position: relative;
    display: inline-block;
}

.cp-underline-slot {
    position: absolute;
    left: -4px;
    right: -4px;
    bottom: -11px;
    width: calc(100% + 8px);
    height: 18px;
    pointer-events: none;
}

.cp-underline-svg {
    width: 100%;
    height: 18px;
    display: block;
}

.cp-hand-note {
    font-family: 'Caveat', cursive;
    font-size: 16px;
    font-weight: 600;
    letter-spacing: 0.01em;
}

/* ============================================================================
   HERO COMPOSITION: SEAMLESS 3D ILLUSTRATION (NO SEPARATE BOX BACKGROUND!)
   ============================================================================ */
.cp-hero {
    padding: 6.8rem 0 4.5rem 0;
}

.cp-hero-grid {
    display: grid;
    grid-template-columns: 0.94fr 1.06fr;
    align-items: center;
    gap: 2.2rem;
}

.cp-hero-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.85rem;
}

.cp-hero-hint {
    margin-top: 1.35rem;
    font-family: 'Caveat', cursive;
    font-size: 1.18rem;
    color: var(--cp-muted);
}

.cp-sketch-stage {
    position: relative;
    overflow: visible;
    background: transparent;
    border: none;
    border-radius: 0;
    box-shadow: none;
    transition: transform 0.25s ease;
    cursor: pointer;
}

.cp-sketch-stage:hover,
.cp-sketch-stage.is-lit {
    transform: translateY(-3px);
}

.cp-hero-photo-backdrop {
    display: block;
    width: 100%;
    height: auto;
    object-fit: contain;
    mix-blend-mode: multiply;
    opacity: 1;
    transition: transform 0.7s cubic-bezier(0.22, 1, 0.36, 1);
}

.cp-sketch-stage:hover .cp-hero-photo-backdrop,
.cp-sketch-stage.is-lit .cp-hero-photo-backdrop {
    transform: scale(1.02);
}

.cp-hero-photo-veil {
    display: none;
}

.cp-hero-sketch-overlay {
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
}

.cp-hero-svg {
    width: 100%;
    height: 100%;
    display: block;
}

/* ============================================================================
   DOODLE & SVG PATH DRAWING ANIMATION SYSTEM
   ============================================================================ */
@keyframes cpSketchDraw {
    from {
        stroke-dashoffset: var(--path-len, 300);
    }
    to {
        stroke-dashoffset: 0;
    }
}

@keyframes cpSoftRise {
    from {
        opacity: 0.78;
        transform: translateY(10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.cp-draw-path {
    stroke-dasharray: var(--path-len, 300);
    stroke-dashoffset: 0;
    transition: stroke 0.28s ease, stroke-dashoffset 0.6s ease;
}

.is-drawn .cp-draw-path,
.cp-hero-drawn .cp-draw-path {
    animation: cpSketchDraw 1.25s cubic-bezier(0.22, 1, 0.36, 1) var(--draw-delay, 0s) both;
}

.cp-node-fill {
    transition: fill 0.32s ease, transform 0.32s ease;
    transform-origin: center;
}

.cp-doodle-interactive:hover .cp-node-fill,
.cp-doodle-interactive.is-lit .cp-node-fill {
    fill: var(--cp-sunshine) !important;
}

.cp-doodle-interactive:hover .cp-node-halo,
.cp-doodle-interactive.is-lit .cp-node-halo {
    opacity: 0.62;
}

.cp-doodle-interactive:hover .cp-doodle-arrow,
.cp-doodle-interactive.is-lit .cp-doodle-arrow {
    stroke: var(--cp-gold);
}

/* Always visible by default so content never disappears if IntersectionObserver skips */
.cp-reveal {
    opacity: 1;
    transform: none;
    transition: opacity 0.55s cubic-bezier(0.22, 1, 0.36, 1),
                transform 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.cp-reveal.is-drawn {
    opacity: 1;
    transform: translateY(0);
    animation: cpSoftRise 0.55s cubic-bezier(0.22, 1, 0.36, 1) both;
}

/* ============================================================================
   WHY CIVICPULSE & WHAT YOU CAN EXPLORE CARDS
   ============================================================================ */
.cp-cards-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1.25rem;
    margin-top: 2rem;
}

.cp-doodle-card {
    background: var(--cp-cream);
    border: 1px solid var(--cp-stone);
    border-radius: 14px;
    padding: 1.35rem 1.4rem;
    box-shadow: 0 4px 16px rgba(41, 41, 35, 0.04);
    transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1),
                border-color 0.25s ease,
                box-shadow 0.25s ease,
                background-color 0.25s ease;
    cursor: pointer;
}

.cp-doodle-card:hover,
.cp-doodle-card.is-lit {
    transform: translateY(-4px);
    border-color: var(--cp-gold);
    background-color: #FFFDF7;
    box-shadow: 0 12px 26px rgba(167, 124, 29, 0.14);
}

.cp-mini-doodle {
    width: 48px;
    height: 48px;
    margin-bottom: 0.75rem;
    display: block;
}

.cp-card-title {
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--cp-ink);
    margin: 0 0 0.35rem 0;
}

.cp-card-copy {
    font-size: 0.91rem;
    color: var(--cp-muted);
    margin: 0;
}

/* ============================================================================
   ABOUT & UNSPLASH EDITORIAL IMAGE FRAMES + SKETCH OVERLAYS
   ============================================================================ */
.cp-about-grid {
    display: grid;
    grid-template-columns: 0.95fr 1.05fr;
    align-items: center;
    gap: 3rem;
}

.cp-photo-frame {
    position: relative;
    border-radius: 18px;
    overflow: hidden;
    border: 1px solid var(--cp-stone);
    background: var(--cp-pale);
    box-shadow: 0 14px 34px rgba(41, 41, 35, 0.09);
}

.cp-photo-frame img {
    width: 100%;
    height: 360px;
    object-fit: cover;
    display: block;
    filter: sepia(16%) saturate(90%) contrast(1.03);
    transition: transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
}

.cp-photo-frame:hover img {
    transform: scale(1.03);
}

.cp-photo-overlay {
    position: absolute;
    inset: 0;
    background: linear-gradient(180deg, rgba(247, 244, 232, 0.08) 32%, rgba(41, 41, 35, 0.64) 100%);
    pointer-events: none;
}

.cp-photo-sketch-overlay {
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
}

.cp-photo-sketch-svg {
    width: 100%;
    height: 100%;
    display: block;
}

.cp-photo-caption {
    position: absolute;
    left: 1rem;
    right: 1rem;
    bottom: 0.85rem;
    z-index: 3;
    color: #FFFDF5;
    font-size: 0.82rem;
    font-weight: 600;
}

.cp-about-list {
    list-style: none;
    padding: 0;
    margin: 1.25rem 0 0 0;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.65rem 1rem;
}

.cp-about-list li {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.92rem;
    font-weight: 600;
    color: var(--cp-ink);
}

.cp-about-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--cp-gold);
    flex-shrink: 0;
}

/* ============================================================================
   HOW IT WORKS: HORIZONTAL DESKTOP TIMELINE -> VERTICAL MOBILE TIMELINE
   ============================================================================ */
.cp-journey-wrap {
    position: relative;
    margin-top: 2.35rem;
}

.cp-journey-line-svg {
    width: 100%;
    height: 44px;
    display: block;
    margin-bottom: 0.4rem;
}

.cp-steps-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1.2rem;
}

.cp-step-card {
    background: var(--cp-cream);
    border: 1px solid var(--cp-stone);
    border-top: 3px solid var(--cp-gold);
    border-radius: 14px;
    padding: 1.2rem 1.25rem;
    box-shadow: 0 4px 14px rgba(41, 41, 35, 0.05);
    transition: transform 0.24s ease, border-color 0.24s ease;
}

.cp-step-card:hover {
    transform: translateY(-3px);
    border-color: var(--cp-deep-gold);
}

.cp-step-num {
    display: inline-block;
    font-family: 'Caveat', cursive;
    font-size: 1.35rem;
    color: var(--cp-deep-gold);
    margin-bottom: 0.25rem;
}

.cp-tower-strip {
    margin-top: 2.2rem;
    display: grid;
    grid-template-columns: 320px 1fr;
    align-items: center;
    gap: 1.5rem;
    background: var(--cp-cream);
    border: 1px solid var(--cp-stone);
    border-radius: 16px;
    overflow: hidden;
}

.cp-tower-media {
    position: relative;
    height: 195px;
    overflow: hidden;
}

.cp-tower-media img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    filter: sepia(15%) saturate(92%);
}

/* ============================================================================
   FINAL CTA WITH WARM ABSTRACT LIGHT OVERLAY
   ============================================================================ */
.cp-cta-band {
    position: relative;
    border-radius: 20px;
    overflow: hidden;
    border: 1px solid var(--cp-stone);
    background: var(--cp-pale);
    box-shadow: 0 16px 38px rgba(41, 41, 35, 0.08);
}

.cp-cta-bg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.34;
    filter: saturate(90%);
}

.cp-cta-inner {
    position: relative;
    z-index: 1;
    padding: 3.4rem 2.2rem;
    text-align: center;
    background: radial-gradient(circle at center, rgba(255, 253, 245, 0.86) 0%, rgba(243, 237, 207, 0.82) 100%);
}

/* ============================================================================
   CONTACT & FOOTER
   ============================================================================ */
.cp-contact-grid {
    display: grid;
    grid-template-columns: 0.9fr 1.1fr;
    gap: 2.5rem;
    align-items: start;
}

.cp-form-card {
    background: var(--cp-cream);
    border: 1px solid var(--cp-stone);
    border-radius: 16px;
    padding: 1.5rem;
    box-shadow: 0 6px 20px rgba(41, 41, 35, 0.05);
}

.cp-field-label {
    display: block;
    font-size: 0.82rem;
    font-weight: 700;
    color: var(--cp-ink);
    margin: 0 0 0.32rem 0;
}

.cp-input,
.cp-textarea {
    width: 100%;
    padding: 0.62rem 0.78rem;
    margin-bottom: 0.85rem;
    border-radius: 8px;
    border: 1px solid var(--cp-stone);
    background: var(--cp-ivory);
    color: var(--cp-ink);
    font-family: inherit;
    font-size: 0.90rem;
}

.cp-input:focus,
.cp-textarea:focus {
    outline: none;
    border-color: var(--cp-deep-gold);
    box-shadow: 0 0 0 3px rgba(214, 166, 58, 0.22);
}

.cp-contact-status {
    margin-top: 0.85rem;
    padding: 0.75rem 0.9rem;
    border-radius: 10px;
    background: var(--cp-pale);
    border: 1px solid var(--cp-gold);
    font-size: 0.84rem;
    color: var(--cp-ink);
    display: none;
}

.cp-footer {
    background: var(--cp-ink);
    color: var(--cp-ivory);
    padding: 2.6rem 0;
}

.cp-footer-inner {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 1.25rem;
}

.cp-footer a {
    color: var(--cp-sunshine) !important;
    text-decoration: none !important;
    font-size: 0.86rem;
    font-weight: 600;
}

.cp-footer a:hover {
    text-decoration: underline !important;
}

/* Focus accessibility */
.cp-landing-root a:focus-visible,
.cp-landing-root button:focus-visible,
.cp-sketch-stage:focus-visible {
    outline: 2px solid var(--cp-deep-gold);
    outline-offset: 3px;
}

/* ============================================================================
   RESPONSIVE BREAKPOINTS (TABLET & MOBILE)
   ============================================================================ */
@media (max-width: 960px) {
    .cp-hero-grid,
    .cp-about-grid,
    .cp-contact-grid,
    .cp-tower-strip {
        grid-template-columns: 1fr;
    }
    .cp-cards-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .cp-steps-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .cp-journey-line-svg {
        display: none;
    }
}

@media (max-width: 720px) {
    .cp-nav-links {
        display: none;
    }
    .cp-hamburger {
        display: inline-flex;
    }
    .cp-section {
        padding: 3.6rem 0;
    }
    .cp-hero {
        padding: 5.8rem 0 3.2rem 0;
    }
    .cp-cards-grid,
    .cp-about-list {
        grid-template-columns: 1fr;
    }
    .cp-steps-grid {
        grid-template-columns: 1fr;
        border-left: 3px solid var(--cp-gold);
        padding-left: 1.1rem;
    }
    .cp-photo-frame img {
        height: 240px;
    }
}

@media (prefers-reduced-motion: reduce) {
    .cp-draw-path {
        stroke-dashoffset: 0 !important;
        transition: none !important;
    }
    .cp-reveal {
        opacity: 1 !important;
        transform: none !important;
        transition: none !important;
    }
    * {
        scroll-behavior: auto !important;
        transition-duration: 0.01ms !important;
    }
}
</style>
""".strip()
