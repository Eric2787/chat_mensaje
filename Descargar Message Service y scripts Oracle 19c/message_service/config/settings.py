"""Typed configuration loaded from environment variables."""
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Message Service runtime settings."""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "message-service"
    environment: str = "production"
    log_level: str = "INFO"
    oracle_user: str = "MESSAGE_SERVICE_USER"
    oracle_password: str = Field(min_length=12)
    oracle_dsn: str
    oracle_pool_min: int = 2
    oracle_pool_max: int = 10
    oracle_pool_increment: int = 1
    gateway_base_url: str
    history_base_url: str
    encryption_base_url: str
    audit_base_url: str
    request_timeout_seconds: float = 5.0
    max_message_chars: int = 4000

@lru_cache
def get_settings() -> Settings:
    return Settings()
