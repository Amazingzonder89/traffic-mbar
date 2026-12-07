from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./traffic.db"
    redis_url: str | None = None

    # External sources. Empty key = source disabled, demo data is used instead.
    aerodatabox_key: str | None = None
    aerodatabox_host: str = "aerodatabox.p.rapidapi.com"
    fiingroup_key: str | None = None
    fiingroup_base_url: str = "https://api.fiingroup.vn"
    anthropic_api_key: str | None = None  # stage 2: news NLG
    anthropic_model: str = "claude-sonnet-5-5"

    # Demo mode generates synthetic, clearly labelled data for every source without a key.
    demo_mode: bool = True

    # API
    api_keys: str = ""  # comma separated; empty = open (dev only)
    rate_limit_per_min: int = 60
    cors_origins: str = "https://traffic.mbar.vn,https://mbar.vn,http://localhost:3000"
    report_ttl_s: int = 3600
    forecast_ttl_s: int = 6 * 3600

    # Freshness thresholds (hours) for the "stale" badge
    stale_hours_flights: int = 12
    stale_hours_stats: int = 24 * 45
    stale_hours_forecast: int = 30

    # Key airports polled every 4-6 h, the rest once a day
    key_airports: str = "SGN,HAN,DAD,CXR,PQC"

    @property
    def api_key_set(self) -> set[str]:
        return {k.strip() for k in self.api_keys.split(",") if k.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
