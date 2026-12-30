FROM python:3.11-slim-bookworm

LABEL org.opencontainers.image.title="ACR-QA Action"
LABEL org.opencontainers.image.description="Deterministic static analysis and severity gates. Optional Groq explanations are off by default."
LABEL org.opencontainers.image.authors="Ahmed Mahmoud Abbas <ahmedabbass871@gmail.com>"
LABEL org.opencontainers.image.source="https://github.com/ahmed-145/acrqa-action"
LABEL org.opencontainers.image.licenses="AGPL-3.0"

RUN apt-get update && apt-get install -y --no-install-recommends git nodejs npm \
    && rm -rf /var/lib/apt/lists/*
RUN npm install -g eslint@9.39.1

# Semgrep requires a different version of rich from acrqa.
RUN python -m venv /opt/semgrep \
    && /opt/semgrep/bin/pip install --no-cache-dir semgrep==1.145.0 pydantic==2.12.5
ENV PATH="$PATH:/opt/semgrep/bin"

ARG ACRQA_VERSION=4.6.0
LABEL org.opencontainers.image.version="${ACRQA_VERSION}"
RUN pip install --no-cache-dir "acrqa==${ACRQA_VERSION}" bandit==1.8.6 ruff==0.6.0

COPY entrypoint.sh scan.py /opt/action/
ENTRYPOINT ["bash", "/opt/action/entrypoint.sh"]
