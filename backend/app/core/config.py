"""Application settings, loaded from environment variables (never hardcoded secrets)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "change-me-generate-a-long-random-string"  # noqa: S105  # nosec B105


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AutoOps AI"
    version: str = "0.1.0"
    environment: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # Security
    jwt_secret_key: str = INSECURE_DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_minutes: int = 60 * 24 * 7
    token_encryption_key: str = ""
    rate_limit_login_per_minute: int = 10

    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_name: str = "Platform Admin"

    # Data stores
    database_url: str = "postgresql+psycopg://autoops:autoops@localhost:5432/autoops"
    redis_url: str = "redis://localhost:6379/0"

    # Optional integrations — empty string means "not configured"
    github_token: str = ""
    github_webhook_secret: str = ""
    jenkins_url: str = ""
    jenkins_user: str = ""
    jenkins_api_token: str = ""
    prometheus_url: str = ""
    loki_url: str = ""
    alertmanager_url: str = ""
    grafana_url: str = ""
    kubeconfig_path: str = ""

    ai_provider: Literal["rule-based", "openai", "local"] = "rule-based"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    local_llm_base_url: str = ""
    local_llm_model: str = ""

    integration_timeout_seconds: float = Field(default=3.0, gt=0)
    # Externally reachable base URL of this API (used to build the GitHub webhook payload URL).
    # Locally, point a relay such as smee.io at http://localhost:8000/api/v1/webhooks/github.
    public_api_url: str = "http://localhost:8000"
    github_api_url: str = "https://api.github.com"
    github_cache_seconds: int = Field(default=60, ge=0)

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        # Accept plain postgres:// URLs (as given by many cloud providers) and use psycopg3.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_for_runtime(self) -> None:
        """Fail fast on insecure configuration outside development/test."""
        if self.environment in ("production", "staging"):
            if self.jwt_secret_key == INSECURE_DEFAULT_SECRET or len(self.jwt_secret_key) < 32:
                raise RuntimeError("JWT_SECRET_KEY must be set to a random value of at least 32 characters")
            if not self.token_encryption_key:
                raise RuntimeError("TOKEN_ENCRYPTION_KEY must be set outside development")


@lru_cache
def get_settings() -> Settings:
    return Settings()
