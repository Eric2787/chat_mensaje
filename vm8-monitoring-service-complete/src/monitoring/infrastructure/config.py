from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MONITOR_", env_file=".env", extra="ignore")
    oracle_user: str
    oracle_password: SecretStr
    oracle_dsn: str
    admin_api_key: SecretStr = Field(min_length=32)
    heartbeat_secret: SecretStr = Field(min_length=32)
    audit_base_url: str
    audit_bearer_token: SecretStr
    check_interval_seconds: int = Field(default=5, ge=1, le=300)
    http_timeout_seconds: float = Field(default=2, gt=0, le=30)
    heartbeat_ttl_seconds: int = Field(default=15, ge=5, le=3600)
    degraded_latency_ms: int = Field(default=1000, ge=1)
    failures_before_down: int = Field(default=2, ge=1, le=10)
    log_level: str = "INFO"
