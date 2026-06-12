from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    NEWS_API_KEY: Optional[str] = None
    DATABASE_URL: str = "sqlite:///./drone_news.db"
    NEWS_REFRESH_ON_STARTUP: bool = False
    NEWS_API_PAGE_SIZE: int = Field(default=50, ge=1, le=100)
    NEWS_API_TIMEOUT_SECONDS: int = Field(default=10, ge=1, le=60)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
