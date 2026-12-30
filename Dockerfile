# ==============================================================================
# CivicPulse Dockerfile (Week 1 Environment Scaffolding)
# Status: Prepared for future Streamlit dashboard & analytical pipeline.
# Note: The Streamlit dashboard entrypoint (e.g., src/civicpulse/dashboard/app.py)
# has NOT been implemented yet; see docs/design_document.md.
# ==============================================================================

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Create a non-root user for runtime execution
RUN groupadd --system civicpulse \
    && useradd --system --gid civicpulse --create-home civicpulse

# Install Python dependencies
COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && pip install -r requirements.txt

# Copy non-sensitive project files selectively (never bake data/ or secrets)
COPY pytest.ini ./
COPY config/ ./config/
COPY scripts/ ./scripts/
COPY sql/ ./sql/
COPY src/ ./src/
COPY tests/ ./tests/

RUN chown -R civicpulse:civicpulse /app

USER civicpulse

EXPOSE 8501

# Week 1 default command runs smoke tests because the Streamlit app is not yet implemented.
# Future command once dashboard is implemented:
# CMD ["streamlit", "run", "src/civicpulse/dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
CMD ["pytest"]
