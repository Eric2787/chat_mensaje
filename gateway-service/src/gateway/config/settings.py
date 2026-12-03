from pydantic_settings import BaseSettings, SettingsConfigDict

#BaseSettings es una clase pydantic que lee variables de entorno y de archivos.env por ti

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env") #le dice dónde está el archivo. Se busca desde la carpeta donde ejecutas el comando.

    gateway_host: str = "0.0.0.0" #una configuración con valor por defecto. Si no aparece en el .env, usa ese valor.
    gateway_port: int = 8000 
    auth_service_url: str #sin valor por defecto, así que es obligatoria. Si falta en el .env, el programa se detiene con un error claro. Es mejor fallar al arrancar que fallar a media conexión.
    message_service_url: str #mensaje
    log_level: str = "INFO"
    auth_mode: str = "http" 
    message_mode: str = "http"


settings = Settings() #Crea el objeto ya cargado. El resto del código lo importará.