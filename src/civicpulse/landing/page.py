"""CivicPulse editorial product landing page assembly and routing integration."""

from __future__ import annotations

import base64
import html
import json

from civicpulse.landing.illustrations import build_svg_registry
from civicpulse.landing.images import LANDING_UNSPLASH_IMAGES, get_hero_gateway_src
from civicpulse.landing.styles import build_landing_css

LANDING_SECTIONS: tuple[str, ...] = (
    "hero",
    "why-civicpulse",
    "about",
    "how-it-works",
    "explore",
    "contact",
)


def build_landing_page_html(*, dashboard_href: str = "?view=dashboard") -> str:
    """Build the full interactive Golden Horizon landing page HTML/CSS/JS document."""
    css = build_landing_css()
    dash_url = html.escape(dashboard_href, quote=True)

    hero_gateway_src = get_hero_gateway_src()
    fiber_img = LANDING_UNSPLASH_IMAGES["fiber_switch"]
    tower_img = LANDING_UNSPLASH_IMAGES["telecom_tower"]
    cta_bg_img = LANDING_UNSPLASH_IMAGES["warm_light_cta"]

    svg_registry = build_svg_registry()
    svg_registry_b64 = base64.b64encode(
        json.dumps(svg_registry).encode("utf-8")
    ).decode("ascii")

    why_cards = [
        (
            "why-visibility",
            "Complaint Visibility",
            "Turn scattered monthly broadband exports into one clear operational record.",
        ),
        (
            "why-repeat",
            "Recurring Fault Loops",
            "Spot repeat complaints within a 7-day inclusive window across grouped fault types.",
        ),
        (
            "why-areas",
            "Area Comparisons",
            "Compare service demand across Kochi, Thrissur, Alappuzha, and Unallocated areas.",
        ),
        (
            "why-resolution",
            "Resolution Patterns",
            "Track provisional CREATED-to-CLOSED elapsed times alongside SLA thresholds.",
        ),
        (
            "why-decisions",
            "Operational Clarity",
            "Identify which fault categories and areas generate repeat support load.",
        ),
    ]
    why_html = "\n".join(
        f"""
        <article class="cp-doodle-card cp-doodle-interactive cp-reveal" tabindex="0">
          <div class="cp-svg-slot" data-svg="{slot_key}"></div>
          <h3 class="cp-card-title">{html.escape(title)}</h3>
          <p class="cp-card-copy">{html.escape(copy)}</p>
        </article>
        """
        for slot_key, title, copy in why_cards
    )

    steps = [
        (
            "01",
            "Collect",
            "Monthly service-ticket CSV exports enter the ingestion workflow in any order.",
        ),
        (
            "02",
            "Organize",
            "Records are validated, PII is stripped, and invalid rows are quarantined with reason codes.",
        ),
        (
            "03",
            "Analyze",
            "Centralized service measures, SLA shares, and daily aggregates are calculated in DuckDB.",
        ),
        (
            "04",
            "Understand",
            "Teams filter trends, area rankings, and diagnostics directly in the dashboard.",
        ),
    ]
    steps_html = "\n".join(
        f"""
        <div class="cp-step-card cp-reveal">
          <span class="cp-step-num">Step {num}</span>
          <h3 class="cp-card-title">{html.escape(title)}</h3>
          <p class="cp-card-copy">{html.escape(desc)}</p>
        </div>
        """
        for num, title, desc in steps
    )

    explore_features = [
        (
            "feat-ticket-analytics",
            "Ticket Analytics",
            "Inspect qualifying volume, closure counts, SLA eligibility, and AWAITING CUSTOMER separation.",
        ),
        (
            "feat-area-performance",
            "Area Performance",
            "Explore areas ranked descending by ticket volume with backlog and provisional speed metrics.",
        ),
        (
            "feat-category-analysis",
            "Category Analysis",
            "Compare connectivity faults against speed and Wi-Fi issues across confirmed fault groups.",
        ),
        (
            "feat-daily-trends",
            "Daily Trends",
            "Track daily complaint arrival by CREATED date with zero-filled calendar continuity.",
        ),
        (
            "feat-service-measures",
            "Service Performance Measures",
            "Review centralized Volume, Median & P90 Time to Close, Backlog, and SLA Compliance.",
        ),
    ]
    explore_html = "\n".join(
        f"""
        <article class="cp-doodle-card cp-doodle-interactive cp-reveal" tabindex="0">
          <div class="cp-svg-slot" data-svg="{slot_key}"></div>
          <h3 class="cp-card-title">{html.escape(title)}</h3>
          <p class="cp-card-copy">{html.escape(desc)}</p>
        </article>
        """
        for slot_key, title, desc in explore_features
    )

    script = """
<script>
(function () {
  const root = document.querySelector(".cp-landing-root");
  if (!root) return;

  // Decode SVG registry from Base64 so DOMPurify never strips inline script tags
  const SVG_B64 = "__SVG_REGISTRY_B64__";
  let SVG_MAP = {};
  try {
    const rawBytes = Uint8Array.from(atob(SVG_B64), (ch) => ch.charCodeAt(0));
    SVG_MAP = JSON.parse(new TextDecoder("utf-8").decode(rawBytes));
  } catch (err) {
    SVG_MAP = {};
  }
  root.querySelectorAll("[data-svg]").forEach((slot) => {
    const key = slot.getAttribute("data-svg");
    if (key && SVG_MAP[key]) {
      slot.innerHTML = SVG_MAP[key];
    }
  });

  // Graceful fallback if an external image fails to load
  root.querySelectorAll("img").forEach((imgEl) => {
    imgEl.addEventListener("error", () => {
      imgEl.style.display = "none";
    });
  });

  // Draw hero SVG sketch progressively right after mount
  requestAnimationFrame(() => {
    setTimeout(() => {
      const hero = root.querySelector(".cp-hero");
      if (hero) hero.classList.add("cp-hero-drawn");
    }, 80);
  });

  // Scroll-triggered SVG stroke drawing & section reveals
  const revealTargets = root.querySelectorAll(
    ".cp-reveal, .cp-journey-wrap, .cp-doodle-interactive, .cp-photo-frame, .cp-tower-media"
  );
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-drawn");
          }
        });
      },
      { threshold: 0.08 }
    );
    revealTargets.forEach((el) => observer.observe(el));
    setTimeout(() => {
      revealTargets.forEach((el) => el.classList.add("is-drawn"));
    }, 650);
  } else {
    revealTargets.forEach((el) => el.classList.add("is-drawn"));
  }

  // Touch & keyboard golden illumination for hand-drawn doodles
  root.querySelectorAll(".cp-doodle-interactive").forEach((el) => {
    el.addEventListener("click", () => {
      el.classList.toggle("is-lit");
    });
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        el.classList.toggle("is-lit");
      }
    });
  });

  // Sticky navbar scroll shadow + scroll-spy active section + subtle image parallax
  const navbar = root.querySelector("#cp-navbar");
  const navLinks = Array.from(root.querySelectorAll(".cp-nav-link[data-section]"));
  const sections = navLinks
    .map((lnk) => root.querySelector("#" + lnk.getAttribute("data-section")))
    .filter(Boolean);
  const parallaxImg = root.querySelector(".cp-parallax-img");

  function onScrollUpdate() {
    const appScroller =
      document.querySelector('[data-testid="stAppViewContainer"]') || document.documentElement;
    const scrollTop = Math.max(window.scrollY || 0, appScroller ? appScroller.scrollTop : 0);

    if (navbar) {
      navbar.classList.toggle("is-scrolled", scrollTop > 18);
    }

    let currentId = sections.length ? sections[0].id : "";
    for (const sec of sections) {
      const rect = sec.getBoundingClientRect();
      if (rect.top <= 140) {
        currentId = sec.id;
      }
    }
    navLinks.forEach((lnk) => {
      lnk.classList.toggle("is-active", lnk.getAttribute("data-section") === currentId);
    });

    if (parallaxImg && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const rect = parallaxImg.getBoundingClientRect();
      const offset = Math.max(-18, Math.min(18, (rect.top - window.innerHeight * 0.5) * -0.04));
      parallaxImg.style.transform = "translateY(" + offset.toFixed(1) + "px) scale(1.04)";
    }
  }

  window.addEventListener("scroll", onScrollUpdate, { passive: true });
  document.addEventListener("scroll", onScrollUpdate, { passive: true, capture: true });
  onScrollUpdate();

  // Smooth anchor navigation across Streamlit scroll containers
  root.querySelectorAll('a[href^="#"]').forEach((anchor) => {
    anchor.addEventListener("click", (ev) => {
      const targetId = anchor.getAttribute("href").slice(1);
      const targetEl = root.querySelector("#" + targetId);
      if (targetEl) {
        ev.preventDefault();
        targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
        const drawer = root.querySelector("#cp-mobile-drawer");
        const burger = root.querySelector("#cp-hamburger-btn");
        if (drawer && drawer.classList.contains("is-open")) {
          drawer.classList.remove("is-open");
          if (burger) burger.setAttribute("aria-expanded", "false");
        }
      }
    });
  });

  // Mobile hamburger drawer toggle
  const burgerBtn = root.querySelector("#cp-hamburger-btn");
  const mobileDrawer = root.querySelector("#cp-mobile-drawer");
  if (burgerBtn && mobileDrawer) {
    burgerBtn.addEventListener("click", () => {
      const isOpen = mobileDrawer.classList.toggle("is-open");
      burgerBtn.setAttribute("aria-expanded", String(isOpen));
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && mobileDrawer.classList.contains("is-open")) {
        mobileDrawer.classList.remove("is-open");
        burgerBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  // Honest Phase 1 inquiry preview (no fabricated email delivery)
  const form = root.querySelector("#cp-contact-form");
  const statusBox = root.querySelector("#cp-contact-status");
  if (form && statusBox) {
    form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const nameVal = (root.querySelector("#cp-contact-name").value || "").trim();
      const msgVal = (root.querySelector("#cp-contact-message").value || "").trim();
      if (!nameVal || !msgVal) {
        statusBox.style.display = "block";
        statusBox.textContent = "Please fill in your name and message to prepare an inquiry preview.";
        return;
      }
      statusBox.style.display = "block";
      statusBox.textContent =
        "Inquiry draft prepared locally (" +
        nameVal +
        "). Automated email or backend delivery is not configured in Phase 1; share notes directly with your LogicVeda mentor or Tarang Broadband project contact.";
    });
  }
})();
</script>
""".strip().replace("__SVG_REGISTRY_B64__", svg_registry_b64)

    return f"""
{css}
<div class="cp-landing-root">
  <!-- Sticky Top Navigation -->
  <header class="cp-navbar" id="cp-navbar">
    <div class="cp-container cp-nav-inner">
      <a href="#hero" class="cp-nav-brand">
        <span class="cp-svg-slot" data-svg="brand-logo"></span>
        <span>CivicPulse</span>
      </a>

      <nav class="cp-nav-links" aria-label="Primary Navigation">
        <a class="cp-nav-link" data-section="why-civicpulse" href="#why-civicpulse">Why CivicPulse</a>
        <a class="cp-nav-link" data-section="about" href="#about">About</a>
        <a class="cp-nav-link" data-section="how-it-works" href="#how-it-works">How It Works</a>
        <a class="cp-nav-link" data-section="contact" href="#contact">Contact</a>
        <a class="cp-btn-gold" href="{dash_url}" target="_self">Dashboard &#8594;</a>
      </nav>

      <button id="cp-hamburger-btn" class="cp-hamburger" type="button"
              aria-label="Toggle navigation menu" aria-expanded="false" aria-controls="cp-mobile-drawer">
        <span style="font-size:1.25rem; line-height:1;">&#9776;</span>
      </button>
    </div>

    <div id="cp-mobile-drawer" class="cp-mobile-drawer" aria-label="Mobile Navigation">
      <a class="cp-nav-link" data-section="why-civicpulse" href="#why-civicpulse">Why CivicPulse</a>
      <a class="cp-nav-link" data-section="about" href="#about">About</a>
      <a class="cp-nav-link" data-section="how-it-works" href="#how-it-works">How It Works</a>
      <a class="cp-nav-link" data-section="explore" href="#explore">Explore Features</a>
      <a class="cp-nav-link" data-section="contact" href="#contact">Contact</a>
      <a class="cp-btn-gold" href="{dash_url}" target="_self" style="margin-top:0.35rem;">Open Dashboard &#8594;</a>
    </div>
  </header>

  <main>
    <!-- A. Hero Section (Seamless 3D CivicPulse scene + perimeter sketch callouts) -->
    <section id="hero" class="cp-hero">
      <div class="cp-container cp-hero-grid">
        <div>
          <div class="cp-eyebrow">CivicPulse · Broadband Service Intelligence</div>
          <h1 class="cp-h1">
            Making Every
            <span class="cp-highlight-word">Connection<span class="cp-svg-slot cp-underline-slot" data-svg="headline-underline"></span></span>
            Count.
          </h1>
          <p class="cp-lead">
            Turning broadband service data into clearer insights, better decisions and more reliable customer experiences.
          </p>
          <div class="cp-hero-actions">
            <a class="cp-btn-gold" href="{dash_url}" target="_self">Explore Dashboard &#8594;</a>
            <a class="cp-btn-outline" href="#how-it-works">Discover How It Works</a>
          </div>
          <div class="cp-hero-hint">&#8627; Hover or tap the illustration to illuminate annotations</div>
        </div>

        <div class="cp-sketch-stage cp-doodle-interactive" tabindex="0">
          <img class="cp-hero-photo-backdrop" src="{html.escape(hero_gateway_src, quote=True)}"
               alt="3D CivicPulse broadband service hub connecting tower, homes, fiber cable, and analytics charts" />
          <div class="cp-hero-photo-veil"></div>
          <div class="cp-hero-sketch-overlay">
            <div class="cp-svg-slot cp-svg-slot--block" style="height:100%;" data-svg="hero-sketch"></div>
          </div>
        </div>
      </div>
    </section>

    <!-- B. Why CivicPulse? -->
    <section id="why-civicpulse" class="cp-section cp-section--cream">
      <div class="cp-container">
        <div class="cp-eyebrow">Why CivicPulse?</div>
        <h2 class="cp-h2">Clarity behind every support ticket.</h2>
        <p class="cp-lead">
          Closing a ticket should mean resolving the fault. CivicPulse surfaces recurring complaints, area bottlenecks, and SLA patterns across regional operations.
        </p>
        <div class="cp-cards-grid">
          {why_html}
        </div>
      </div>
    </section>

    <!-- C. About CivicPulse -->
    <section id="about" class="cp-section">
      <div class="cp-container cp-about-grid">
        <div class="cp-photo-frame cp-reveal">
          <img class="cp-parallax-img" src="{html.escape(fiber_img['url'], quote=True)}"
               alt="{html.escape(fiber_img['alt'], quote=True)}" loading="lazy" />
          <div class="cp-photo-overlay"></div>
          <div class="cp-photo-sketch-overlay">
            <div class="cp-svg-slot cp-svg-slot--block" style="height:100%;" data-svg="photo-sketch-about"></div>
          </div>
          <div class="cp-photo-caption">{html.escape(fiber_img['caption'])}</div>
        </div>

        <div class="cp-reveal">
          <div class="cp-eyebrow">About CivicPulse</div>
          <h2 class="cp-h2">Service analytics built for broadband operations.</h2>
          <p class="cp-lead" style="margin-bottom:1.1rem;">
            Developed for the LogicVeda Phase 1 internship project serving Tarang Broadband across Kochi, Thrissur, and Alappuzha, CivicPulse turns validated ticket exports into trustworthy operational visibility.
          </p>
          <ul class="cp-about-list">
            <li><span class="cp-about-dot"></span>Service Analytics</li>
            <li><span class="cp-about-dot"></span>Complaint Patterns</li>
            <li><span class="cp-about-dot"></span>Area Performance</li>
            <li><span class="cp-about-dot"></span>Resolution Monitoring</li>
            <li><span class="cp-about-dot"></span>Operational Visibility</li>
            <li><span class="cp-about-dot"></span>Strict PII Protection</li>
          </ul>
        </div>
      </div>
    </section>

    <!-- D. How It Works -->
    <section id="how-it-works" class="cp-section cp-section--pale">
      <div class="cp-container">
        <div class="cp-eyebrow">How It Works</div>
        <h2 class="cp-h2">Four clear steps from raw export to insight.</h2>
        <p class="cp-lead">
          Every metric in the workspace traces back through one auditable, reproducible DuckDB and Python analytical layer.
        </p>

        <div class="cp-journey-wrap">
          <div class="cp-svg-slot cp-svg-slot--block" data-svg="journey-connector"></div>
          <div class="cp-steps-grid">
            {steps_html}
          </div>
        </div>

        <div class="cp-tower-strip cp-reveal">
          <div class="cp-tower-media">
            <img src="{html.escape(tower_img['url'], quote=True)}"
                 alt="{html.escape(tower_img['alt'], quote=True)}" loading="lazy" />
            <div class="cp-photo-overlay"></div>
            <div class="cp-photo-sketch-overlay">
              <div class="cp-svg-slot cp-svg-slot--block" style="height:100%;" data-svg="photo-sketch-tower"></div>
            </div>
          </div>
          <div style="padding: 1.15rem 1.4rem;">
            <div style="font-weight:700; font-size:1.0rem; color:#292923; margin-bottom:0.3rem;">
              Connected to field teams across 22 operational areas
            </div>
            <p style="margin:0; font-size:0.90rem; color:#77746B;">
              Unallocated areas are surfaced explicitly, test records are filtered out, and personal customer names and phone numbers never leave raw source files.
            </p>
          </div>
        </div>
      </div>
    </section>

    <!-- E. What You Can Explore -->
    <section id="explore" class="cp-section">
      <div class="cp-container">
        <div class="cp-eyebrow">What You Can Explore</div>
        <h2 class="cp-h2">Inside the CivicPulse workspace.</h2>
        <p class="cp-lead">
          Filter by CREATED date, fault category, and service area to inspect live KPIs, ranked tables, and daily trajectories.
        </p>
        <div class="cp-cards-grid">
          {explore_html}
        </div>
      </div>
    </section>

    <!-- F. Final Call to Action -->
    <section class="cp-section cp-section--cream" style="padding: 4rem 0;">
      <div class="cp-container">
        <div class="cp-cta-band cp-reveal">
          <img class="cp-cta-bg" src="{html.escape(cta_bg_img['url'], quote=True)}"
               alt="{html.escape(cta_bg_img['alt'], quote=True)}" loading="lazy" />
          <div class="cp-cta-inner">
            <div class="cp-eyebrow" style="justify-content:center;">Ready to Explore</div>
            <h2 class="cp-h2" style="max-width:18ch; margin:0 auto 1.35rem auto;">
              Turn service data into meaningful action.
            </h2>
            <a class="cp-btn-gold" href="{dash_url}" target="_self">Open CivicPulse Dashboard &#8594;</a>
          </div>
        </div>
      </div>
    </section>

    <!-- G. Contact Section -->
    <section id="contact" class="cp-section">
      <div class="cp-container cp-contact-grid">
        <div class="cp-reveal">
          <div class="cp-eyebrow">Contact & Project Context</div>
          <h2 class="cp-h2">Phase 1 Project Inquiries</h2>
          <p class="cp-lead" style="margin-bottom:1.1rem;">
            CivicPulse is developed under the LogicVeda Technologies Data Science &amp; Analytics internship for Tarang Broadband Private Limited (Kochi, Thrissur, and Alappuzha operations).
          </p>
          <p style="font-size:0.88rem; color:#77746B; margin:0;">
            <strong>Note:</strong> Direct email, phone, and automated mail delivery are not configured in Phase 1. Use the inquiry form beside this notice to draft a message locally, or coordinate via your authorized project channel.
          </p>
        </div>

        <form id="cp-contact-form" class="cp-form-card cp-reveal">
          <label class="cp-field-label" for="cp-contact-name">Your Name</label>
          <input class="cp-input" id="cp-contact-name" type="text" placeholder="Enter your name" required />

          <label class="cp-field-label" for="cp-contact-topic">Inquiry Topic</label>
          <input class="cp-input" id="cp-contact-topic" type="text" placeholder="e.g., Area team review or SLA question" />

          <label class="cp-field-label" for="cp-contact-message">Message</label>
          <textarea class="cp-textarea" id="cp-contact-message" rows="3" placeholder="Write your question or feedback..." required></textarea>

          <button type="submit" class="cp-btn-gold">Prepare Inquiry Preview</button>
          <div id="cp-contact-status" class="cp-contact-status" role="status" aria-live="polite"></div>
        </form>
      </div>
    </section>
  </main>

  <!-- H. Footer -->
  <footer class="cp-footer">
    <div class="cp-container cp-footer-inner">
      <div style="display:flex; align-items:center; gap:0.75rem;">
        <span class="cp-svg-slot" data-svg="brand-logo"></span>
        <div>
          <div style="font-weight:700; font-size:0.96rem; color:#FFFDF5;">CivicPulse</div>
          <div style="font-size:0.78rem; color:#D8D3C5;">Broadband Service Analytics · Phase 1</div>
        </div>
      </div>

      <div style="display:flex; flex-wrap:wrap; gap:1.15rem; align-items:center;">
        <a href="#why-civicpulse">Why CivicPulse</a>
        <a href="#about">About</a>
        <a href="#how-it-works">How It Works</a>
        <a href="#contact">Contact</a>
        <a href="{dash_url}" target="_self">Dashboard &#8594;</a>
      </div>

      <div style="font-size:0.78rem; color:#D8D3C5;">
        &copy; 2026 CivicPulse · LogicVeda Internship Project
      </div>
    </div>
  </footer>
</div>
{script}
""".strip()


def render_landing_page(*, dashboard_href: str = "?view=dashboard") -> None:
    """Render the CivicPulse product landing page as the default Streamlit entry view."""
    import streamlit as st

    st.set_page_config(
        page_title="CivicPulse · Making Every Connection Count",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.html(
        build_landing_page_html(dashboard_href=dashboard_href),
        unsafe_allow_javascript=True,
    )
