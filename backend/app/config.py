from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"  # backend/.env, wherever the app is started from


class Settings(BaseSettings):
    """App settings, read from environment variables or backend/.env.

    Secrets (database passwords, registrar API keys) belong here and never in
    the React app.
    """

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://pricemydomain:pricemydomain@localhost:5432/pricemydomain"

    # Comma-separated list of frontend origins allowed to call the API.
    cors_origins: str = "http://localhost:5173,http://localhost:5180"

    # How long to wait for any single registrar before reporting it as failed.
    provider_timeout_seconds: float = 5.0

    # Where availability comes from: "rdap" = real registry lookups, "demo" = sample data (used in tests).
    availability: str = "rdap"

    # Which registrars supply prices, comma-separated. Real ones: "porkbun" (public, no key),
    # "namesilo" and "dynadot" (need the API keys below). "demo" = made-up sample registrars
    # (used in tests and offline). A registrar whose key is missing is skipped.
    providers: str = "porkbun,namesilo,dynadot"

    # Save every registrar's full price list once a day, for the price-history chart.
    price_snapshots: bool = True
    price_snapshot_hour_utc: int = 1  # hour of the day (UTC) the daily snapshot runs

    # AI name suggestions (spec Phase 6). Without a key, suggestions use simple rules instead.
    # The key stays in backend/.env only: never in the frontend or in git.
    ai_api_key: str = Field(default="", validation_alias=AliasChoices("AI_API_KEY", "CLAUDE_API_KEY"))
    ai_model: str = "claude-opus-5-5"
    ai_timeout_seconds: float = 20.0

    # Registrar API keys. Keep them in backend/.env only: never in the frontend or in git.
    namesilo_api_key: str = ""
    dynadot_api_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def provider_list(self) -> list[str]:
        return [p.strip().lower() for p in self.providers.split(",") if p.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
