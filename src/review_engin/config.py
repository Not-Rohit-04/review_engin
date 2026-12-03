from pydantic import PostgresDsn, Secret
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: Secret[PostgresDsn]

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"


settings = Settings()
