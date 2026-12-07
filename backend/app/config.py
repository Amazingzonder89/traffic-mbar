from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./traffic.db"
    redis_url: str | None = None

    # External sources. Empty key = source disabled, demo data is used instead.
    # The whole service runs on free sources. The only optional key is AeroDataBox's FREE Basic plan
    # (no card); a hard monthly budget keeps it inside the free quota.
    aerodatabox_key: str | None = None
    aerodatabox_host: str = "aerodatabox.p.rapidapi.com"
    aerodatabox_monthly_units: int = 380  # Basic plan = 400 units; never exceed
    aerodatabox_airports: str = "CXR,PQC,DAD"
    live_signals: bool = True  # fetch free live signals (NASA POWER, MET Norway, CBR, Wikipedia, GDELT, RSS)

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
