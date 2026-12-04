from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "production"; log_level: str = "INFO"; max_payload_bytes: int = 1_048_576
    oracle_dsn: str; oracle_user: str; oracle_password: str
    request_timeout_seconds: float = 5.0
