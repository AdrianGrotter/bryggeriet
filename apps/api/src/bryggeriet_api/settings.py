"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the Bryggeriet API."""

    database_url: str = (
        "postgresql+asyncpg://bryggeriet:bryggeriet@localhost:5432/bryggeriet"
    )
    web_origin: str = "http://localhost:3000"
    environment: Literal["local", "preview", "production"] = "local"

    model_config = SettingsConfigDict(
        env_prefix="BRYGGERIET_",
        env_file=".env",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
