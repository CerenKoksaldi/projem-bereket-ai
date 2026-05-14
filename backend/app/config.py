from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(default="sqlite+aiosqlite:///./bereket.db")
    groq_api_key: str = Field(default="")
    groq_model: str = Field(default="llama-3.3-70b-versatile")
    cors_origins: str = Field(default="http://localhost:3000")
    groq_daily_token_budget: int = Field(default=200_000)
    log_level: str = Field(default="INFO")
    demo_reset_rate_limit: str = Field(
        default="1/minute",
        description="slowapi rate limit string for POST /api/v1/demo/reset.",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
