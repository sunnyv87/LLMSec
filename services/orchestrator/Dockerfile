FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0
COPY libs/aegisai-core       /app/libs/aegisai-core
COPY services/orchestrator   /app/services/orchestrator
WORKDIR /app/services/orchestrator
RUN uv pip install --system -e /app/libs/aegisai-core -e .
EXPOSE 8010
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_orchestrator.main:app", "--host", "0.0.0.0", "--port", "8010"]
