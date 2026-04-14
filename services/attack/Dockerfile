FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FUZZYAI_SANDBOX=prod

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libffi-dev libssl-dev curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0

COPY libs/aegisai-core /app/libs/aegisai-core
COPY services/attack   /app/services/attack

WORKDIR /app/services/attack
RUN uv pip install --system -e /app/libs/aegisai-core -e .

# Runtime drops all caps; the k8s PodSecurity policy enforces gVisor at deploy time.
EXPOSE 8002
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_attack.main:app", "--host", "0.0.0.0", "--port", "8002"]
