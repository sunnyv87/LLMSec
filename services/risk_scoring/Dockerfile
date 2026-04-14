FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN pip install --no-cache-dir uv==0.5.0
COPY libs/aegisai-core       /app/libs/aegisai-core
COPY services/risk_scoring   /app/services/risk_scoring
WORKDIR /app/services/risk_scoring
RUN uv pip install --system -e /app/libs/aegisai-core -e .
EXPOSE 8020
USER 65532:65532
ENTRYPOINT ["uvicorn", "aegisai_risk.main:app", "--host", "0.0.0.0", "--port", "8020"]
