FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0
COPY libs/aegisai-core     /app/libs/aegisai-core
COPY services/normalizer   /app/services/normalizer
WORKDIR /app/services/normalizer
RUN uv pip install --system -e /app/libs/aegisai-core -e .
USER 65532:65532
ENTRYPOINT ["python", "-m", "aegisai_normalizer.main"]
