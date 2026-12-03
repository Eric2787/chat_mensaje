from functools import lru_cache
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config=SettingsConfigDict(env_prefix="AUDIT_",env_file=".env",extra="ignore")
    service_name:str="audit-service"; environment:str="production"; log_level:str="INFO"
    db_user:str="audit_app"; db_password:SecretStr=SecretStr("change-me"); db_dsn:str="localhost:1521/CHATDB"
    pool_min:int=Field(2,ge=1); pool_max:int=Field(10,ge=1); pool_increment:int=Field(1,ge=1)
    ingest_api_key:SecretStr=SecretStr("replace-me"); gateway_hmac_secret:SecretStr=SecretStr("replace-me")
    signature_tolerance_seconds:int=Field(300,ge=30,le=900); max_metadata_bytes:int=Field(16384,ge=1024,le=65536)
@lru_cache
def get_settings()->Settings: return Settings()
