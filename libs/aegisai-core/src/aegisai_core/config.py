"""Centralised settings via pydantic-settings.

Every service imports `settings` from here so configuration comes from a single
typed source. Environment variables are prefixed with ``AEGIS_``.
"""

from __future__ import annotations

from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AEGIS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "local"
    log_level: str = "INFO"
    cell_id: str = "cell-local"

    # Postgres
    db_url: str = "postgresql+asyncpg://aegis:aegis@localhost:5432/aegis"
    db_app_role: str = "aegis_app"

    # Kafka
    kafka_bootstrap: str = "localhost:9092"
    kafka_client_id: str = "aegisai"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # S3 / MinIO
    s3_endpoint: str | None = None
    s3_bucket: str = "aegisai-local"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "us-east-1"

    # Temporal
    temporal_host: str = "localhost:7233"
    temporal_namespace: str = "default"
    temporal_task_queue: str = "aegisai-redteam"

    # Auth
    jwt_issuer: str = "aegisai-dev"
    jwt_audience: str = "aegisai"
    jwt_secret: str = Field(default="dev-only-change-me-at-least-32-chars-long-please")
    dev_token: str = "dev-bearer-token"

    # Internal URLs (service-to-service)
    url_scanner: str = "http://localhost:8001"
    url_attack: str = "http://localhost:8002"
    url_eval: str = "http://localhost:8003"
    url_orchestrator: str = "http://localhost:8010"
    url_risk: str = "http://localhost:8020"
    url_findings: str = "http://localhost:8030"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
