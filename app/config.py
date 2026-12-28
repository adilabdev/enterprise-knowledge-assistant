"""Tum ayarlar tek yerde. Degerler .env dosyasindan veya ortam degiskenlerinden okunur."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_user: str = "eka"
    postgres_password: str = ""      # koda sifre yazilmaz
    postgres_db: str = "eka"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433
    qdrant_url: str = "http://127.0.0.1:6333"
    ollama_url: str = "http://127.0.0.1:11434"
    log_level: str = "INFO"
    collection: str = "documents"
    llm_model: str = "gemma3:4b"
    llm_num_ctx: int = 4096
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60


settings = Settings()
