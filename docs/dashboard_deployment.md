# CivicPulse – Streamlit Dashboard Deployment Readiness Guide

## 1. Deployment Status Matrix

| Stage | Status | Notes |
| :--- | :--- | :--- |
| **Locally working** | Verified on `feature/week3-dashboard` | Launches cleanly via `streamlit run app.py` (or `src/civicpulse/dashboard/app.py`). |
| **Deployment-ready** | Ready (pending merge & user approval to deploy) | Entry point (`app.py`), `requirements.txt`, `.streamlit/config.toml`, and synthetic preview fallback are configured. |
| **Publicly deployed & verified** | **Not Yet Deployed** | Public Streamlit Community Cloud URL has not been created or tested from an external device yet. |

---

## 2. Hosting Option: Streamlit Community Cloud

Streamlit Community Cloud is the simplest zero-cost public hosting option compatible with this repository:

- **Repository:** `https://github.com/SriPonRama/CivicPulse` (public repository)
- **Recommended Branch:** `main` (after reviewing, pushing, and merging `feature/week3-dashboard`)
- **Main file path (Entry Point):** `app.py` (thin root wrapper that adds `src/` to `sys.path`, serves the default landing page at `/` / `?view=landing`, and routes `?view=dashboard` to `civicpulse.dashboard.app.render_dashboard()`)
- **Dependencies:** `requirements.txt` (`duckdb>=1.0.0`, `polars>=1.0.0`, `pyarrow>=16.0.0`, `pandera>=0.20.0`, `streamlit>=1.36.0`, `pyyaml>=6.0.1`, `pytest>=8.0.0`; resolves latest compatible Streamlit `1.68.0`, `pandas`, and `altair` on clean cloud builds)
- **Python Version:** `3.11` (select Python **3.11** under **Advanced settings** when deploying on Streamlit Community Cloud)
- **Runtime Assets:** All local imagery required for the landing page (`src/civicpulse/landing/assets/hero_gateway.jpg`) and configuration (`.streamlit/config.toml`) use repository-relative paths with no local-only filesystem dependencies.
- **Secrets Required:** None (no API keys, passwords, or `.streamlit/secrets.toml` required)

---

## 3. Data Availability & Confidentiality in Cloud Deployment

- Actual Tarang Broadband raw CSVs, DuckDB databases (`data/processed/civicpulse.duckdb`), and Parquet exports are intentionally excluded by `.gitignore` and **never pushed to GitHub**.
- Because local Parquet/DuckDB files do not exist in the cloud container, `civicpulse.dashboard.data.load_dashboard_dataset()` automatically activates **Synthetic Preview Mode** when `data/processed/` contains no analytical files.
- The dashboard displays a prominent **Synthetic Preview Data · Demo Mode** banner and uses non-confidential synthetic records only, exposing zero customer names (`CUST_NAME`) or phone numbers (`PHONE`).

---

## 4. Exact Steps to Publish on Streamlit Community Cloud

1. Merge the approved `feature/week3-dashboard` PR into `main` on GitHub.
2. Sign in to [share.streamlit.io](https://share.streamlit.io) with the `SriPonRama` GitHub account.
3. Click **Create app** → **Yup, I have an app** (Deploy a public app from GitHub).
4. Configure deployment settings:
   - **Repository:** `SriPonRama/CivicPulse`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **Advanced settings → Python version:** `3.11`
5. Click **Deploy!** and wait for dependency installation and startup.
6. Verify the generated `https://*.streamlit.app` URL from a **separate device or incognito browser** (desktop and mobile):
   - Confirm filters (Date, Category, Area) update the KPI cards, ranked area table, and daily trend chart.
   - Confirm sidebar navigation and collapse/expand toggle work cleanly.
   - Confirm zero console errors or broken images.
