FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0
COPY libs/aegisai-core  /app/libs/aegisai-core
COPY services/tenant    /app/services/tenant
WORKDIR /app/services/tenant
RUN uv pip install --system -e /app/libs/aegisai-core -e .
EXPOSE 8050
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_tenant.main:app", "--host", "0.0.0.0", "--port", "8050"]
