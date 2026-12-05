from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional
import secrets
import os


class Settings(BaseSettings):
    # App
    APP_ENV: str = "development"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database - defaults to SQLite for local dev
    DATABASE_URL: str = "sqlite+aiosqlite:///./voiceguard_local.db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    # Redis (optional - empty means no Celery)
    REDIS_URL: Optional[str] = None
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None

    # LLM (optional)
    OPENAI_API_KEY: Optional[str] = None
    LLM_PROVIDER: str = "none"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: int = 10

    # Rate Limiting
    RATE_LIMIT_CALLS_PER_MINUTE: int = 1000
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20

    # Features
    PII_REDACTION_ENABLED: bool = True

    # Workers
    CELERY_WORKER_CONCURRENCY: int = 4
    AUDIT_QUEUE: str = "audits"
    ALERT_QUEUE: str = "alerts"

    # Logging
    LOG_LEVEL: str = "INFO"

    # Risk Score Weights
    RISK_WEIGHT_LOW: float = 20.0
    RISK_WEIGHT_MEDIUM: float = 40.0
    RISK_WEIGHT_HIGH: float = 70.0
    RISK_WEIGHT_CRITICAL: float = 100.0

    # Risk Bands
    RISK_BAND_SAFE_MAX: float = 19.0
    RISK_BAND_LOW_MAX: float = 39.0
    RISK_BAND_MEDIUM_MAX: float = 69.0
    RISK_BAND_HIGH_MAX: float = 89.0

    @property
    def use_sqlite(self) -> bool:
        return "sqlite" in self.DATABASE_URL

    @property
    def use_celery(self) -> bool:
        return bool(self.CELERY_BROKER_URL)

    model_config = {
        "env_file": os.environ.get("ENV_FILE", ".env.local"),
        "case_sensitive": True,
        "extra": "ignore",
    }


settings = Settings()
