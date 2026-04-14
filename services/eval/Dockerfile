FROM node:20-bookworm-slim AS node-build
WORKDIR /app/worker-node
COPY services/eval/worker-node/package.json services/eval/worker-node/tsconfig.json ./
COPY services/eval/worker-node/src ./src
RUN npm ci && npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PROMPTFOO_CACHE_ENABLED=false

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl ca-certificates gnupg git \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0

COPY libs/aegisai-core /app/libs/aegisai-core
COPY services/eval     /app/services/eval
COPY --from=node-build /app/worker-node/dist  /app/services/eval/worker-node/dist
COPY --from=node-build /app/worker-node/node_modules /app/services/eval/worker-node/node_modules

WORKDIR /app/services/eval
RUN uv pip install --system -e /app/libs/aegisai-core -e .

EXPOSE 8003
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_eval.main:app", "--host", "0.0.0.0", "--port", "8003"]
