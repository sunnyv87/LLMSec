FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0
COPY libs/aegisai-core        /app/libs/aegisai-core
COPY services/finding_store   /app/services/finding_store
WORKDIR /app/services/finding_store
RUN uv pip install --system -e /app/libs/aegisai-core -e .
EXPOSE 8030
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_findings.main:app", "--host", "0.0.0.0", "--port", "8030"]
