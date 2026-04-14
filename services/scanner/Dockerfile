FROM python:3.12-slim AS base

# Garak needs build tooling for some optional deps; keep the image slim.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    GARAK_PLUGIN_PATH=/opt/aegisai/garak_plugins

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libffi-dev libssl-dev curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install uv
RUN pip install --no-cache-dir uv==0.5.0

# Copy shared lib + service
COPY libs/aegisai-core /app/libs/aegisai-core
COPY services/scanner  /app/services/scanner

WORKDIR /app/services/scanner
RUN uv pip install --system -e /app/libs/aegisai-core -e .

# AegisAI Garak plugin pack
RUN mkdir -p /opt/aegisai/garak_plugins
COPY services/scanner/src/aegisai_scanner/plugins /opt/aegisai/garak_plugins

EXPOSE 8001
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_scanner.main:app", "--host", "0.0.0.0", "--port", "8001"]
