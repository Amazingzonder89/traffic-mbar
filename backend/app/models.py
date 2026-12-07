"""Data model (ТЗ §5). Works on PostgreSQL (prod) and SQLite (dev)."""
from datetime import date, datetime

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class City(Base):
    __tablename__ = "city"
    id: Mapped[int] = mapped_column(primary_key=True)
    iata: Mapped[str] = mapped_column(String(3), unique=True, index=True)
    icao: Mapped[str] = mapped_column(String(4))
    name_ru: Mapped[str] = mapped_column(String(80))
    name_en: Mapped[str] = mapped_column(String(80))
    name_vi: Mapped[str] = mapped_column(String(80))
    province: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    # full = forecast + flights; partial = annual/monthly stats only (no forecast yet)
    tier: Mapped[str] = mapped_column(String(10), default="partial")
    poll_hours: Mapped[int] = mapped_column(Integer, default=24)  # AeroDataBox polling interval
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Source(Base):
    __tablename__ = "source"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))  # stats | flights | news | holidays | weather
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class VisitorStat(Base):
    __tablename__ = "visitor_stat"
    __table_args__ = (UniqueConstraint("city_id", "period_type", "period", "visitors_type", "source_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int | None] = mapped_column(ForeignKey("city.id"), index=True)  # NULL = whole country
    period_type: Mapped[str] = mapped_column(String(8))  # month | quarter | year
    period: Mapped[date] = mapped_column(Date, index=True)  # first day of period
    visitors_type: Mapped[str] = mapped_column(String(14))  # international | domestic
    value: Mapped[float] = mapped_column(Float)
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=False)
    source_id: Mapped[str] = mapped_column(ForeignKey("source.id"))


class TourismRevenue(Base):
    __tablename__ = "tourism_revenue"
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int | None] = mapped_column(ForeignKey("city.id"))
    year: Mapped[int] = mapped_column(Integer)
    value_bn_vnd: Mapped[float] = mapped_column(Float)
    source_id: Mapped[str] = mapped_column(ForeignKey("source.id"))


class FlightArrival(Base):
    __tablename__ = "flight_arrival"
    __table_args__ = (UniqueConstraint("airport_iata", "date_hour", "origin_country", "airline"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    airport_iata: Mapped[str] = mapped_column(String(3), index=True)
    date_hour: Mapped[datetime] = mapped_column(DateTime, index=True)
    flight_count: Mapped[int] = mapped_column(Integer)
    origin_country: Mapped[str] = mapped_column(String(2))
    airline: Mapped[str] = mapped_column(String(8), default="*")
    source_id: Mapped[str] = mapped_column(ForeignKey("source.id"))


class NewsEvent(Base):
    __tablename__ = "news_event"
    id: Mapped[int] = mapped_column(primary_key=True)
    published_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    source_url: Mapped[str] = mapped_column(String(500), unique=True)
    source_name: Mapped[str] = mapped_column(String(80))
    city_id: Mapped[int | None] = mapped_column(ForeignKey("city.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(20))  # visa | flights | festival | weather | macro | politics
    impact_score: Mapped[float] = mapped_column(Float)  # -1..+1
    market: Mapped[str | None] = mapped_column(String(2), index=True)  # origin market it affects (RU, KR, …), NULL = all
    half_life_days: Mapped[int] = mapped_column(Integer, default=14)  # how fast the effect fades
    title_ru: Mapped[str] = mapped_column(Text)
    title_en: Mapped[str] = mapped_column(Text)
    summary_ru: Mapped[str] = mapped_column(Text)
    summary_en: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(ForeignKey("source.id"))


class Holiday(Base):
    __tablename__ = "holiday"
    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    key: Mapped[str] = mapped_column(String(40))  # tet, hung_kings, reunification, labour, national, local_*
    name_ru: Mapped[str] = mapped_column(String(120))
    name_en: Mapped[str] = mapped_column(String(120))
    city_id: Mapped[int | None] = mapped_column(ForeignKey("city.id"))  # NULL = nationwide
    lower_window: Mapped[int] = mapped_column(Integer, default=0)
    upper_window: Mapped[int] = mapped_column(Integer, default=0)


class Forecast(Base):
    __tablename__ = "forecast"
    __table_args__ = (UniqueConstraint("scope", "target_date", "horizon_days", "model_version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(8), index=True)  # IATA or "VN"
    target_date: Mapped[date] = mapped_column(Date)  # first day of the horizon
    horizon_days: Mapped[int] = mapped_column(Integer)
    point_forecast: Mapped[float] = mapped_column(Float)
    lower_80: Mapped[float] = mapped_column(Float)
    upper_80: Mapped[float] = mapped_column(Float)
    lower_95: Mapped[float] = mapped_column(Float)
    upper_95: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(40))
    mape: Mapped[float | None] = mapped_column(Float)
    drivers_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ReportCache(Base):
    __tablename__ = "report_cache"
    scope: Mapped[str] = mapped_column(String(8), primary_key=True)  # IATA, VN
    payload: Mapped[dict] = mapped_column(JSON)
    built_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class NewsRaw(Base):
    """Raw RSS items (dedup by URL); classified events go to news_event."""
    __tablename__ = "news_raw"
    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(500), unique=True)
    feed: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class MarketArrival(Base):
    """International arrivals by source market (country). scope = 'VN' (national, NSO/NATA) or a city IATA (provincial)."""
    __tablename__ = "market_arrival"
    __table_args__ = (UniqueConstraint("scope", "market", "period", "source_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(3), index=True)
    market: Mapped[str] = mapped_column(String(2), index=True)
    period: Mapped[date] = mapped_column(Date, index=True)  # first day of month
    value: Mapped[float] = mapped_column(Float)
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=False)
    source_id: Mapped[str] = mapped_column(ForeignKey("source.id"))


class CityMarketShare(Base):
    """Official share of a market in a city's international arrivals (e.g. Khánh Hòa: KR 40%, RU+CIS 24%).
    Overrides the share derived from flight origins when present."""
    __tablename__ = "city_market_share"
    __table_args__ = (UniqueConstraint("city_id", "market", "period"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("city.id"), index=True)
    market: Mapped[str] = mapped_column(String(2))
    period: Mapped[date] = mapped_column(Date)  # period the share was published for
    share: Mapped[float] = mapped_column(Float)  # 0..1
    note: Mapped[str] = mapped_column(String(200), default="")


class Signal(Base):
    """Generic daily signal: key = family:market:subject, e.g. wx:RU:temp_anom, search:KR:CXR, fx:RU, news:RU:tone.
    is_forecast marks values that are forecasts (weather 16 d, schedules) rather than observations."""
    __tablename__ = "signal"
    __table_args__ = (UniqueConstraint("key", "day", "is_forecast"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(48), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    value: Mapped[float] = mapped_column(Float)
    is_forecast: Mapped[bool] = mapped_column(Boolean, default=False)
    source_id: Mapped[str] = mapped_column(ForeignKey("source.id"))


class ModelCache(Base):
    """Fitted model + its backtest, reused until the published data changes or it is a week old.
    Daily runs then cost a prediction (~0.2 s) instead of a fit + 6 backtest fits (~6 s) per scope."""
    __tablename__ = "model_cache"
    scope: Mapped[str] = mapped_column(String(8), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(40))
    model_json: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSON)  # mape per model/horizon, ensemble weights
    fitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
