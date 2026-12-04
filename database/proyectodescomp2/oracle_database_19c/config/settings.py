from functools import lru_cache
from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "oracle-database-subsystem"
    app_env: str = "production"
    log_level: str = "INFO"
    oracle_dsn: str
    oracle_user: str
    oracle_password: SecretStr
    oracle_pool_min: int = Field(default=1, ge=1)
    oracle_pool_max: int = Field(default=8, ge=1, le=50)
    oracle_pool_increment: int = Field(default=1, ge=1)
    migrations_path: Path = Path("sql/schema")
    admin_api_key: SecretStr = Field(min_length=32)

@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
