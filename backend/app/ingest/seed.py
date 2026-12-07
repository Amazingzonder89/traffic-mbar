"""Reference + demo seeding. Idempotent: re-running replaces demo rows only."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select

from ..config import get_settings
from ..db import SessionLocal, init_db
from ..models import City, FlightArrival, Holiday, NewsEvent, Source, VisitorStat
from . import demo, reference

log = logging.getLogger(__name__)


def seed_reference() -> None:
    init_db()
    with SessionLocal() as db:
        for iata, icao, ru, en, vi, prov, lat, lon, tier, poll in reference.CITIES:
            c = db.scalar(select(City).where(City.iata == iata))
            if not c:
                c = City(iata=iata)
                db.add(c)
            c.icao, c.name_ru, c.name_en, c.name_vi, c.province = icao, ru, en, vi, prov
            c.lat, c.lon, c.tier, c.poll_hours = lat, lon, tier, poll
        for sid, name, kind in reference.SOURCES:
            s = db.get(Source, sid) or Source(id=sid)
            s.name, s.kind, s.is_demo = name, kind, sid.startswith("demo_")
            db.merge(s)
        db.flush()
        db.execute(delete(Holiday))
        for h in reference.holidays():
            db.add(Holiday(city_id=None, **h))
        ids = {c.iata: c.id for c in db.scalars(select(City))}
        for iata, h in reference.local_festivals():
            db.add(Holiday(city_id=ids[iata], **h))
        db.get(Source, "holidays").last_success_at = datetime.utcnow()
        db.commit()


def seed_demo(today: date | None = None) -> None:
    """Synthetic stats/flights/news for every source that has no key."""
    s = get_settings()
    today = today or date.today()
    last_month = date(today.year, today.month, 1) - timedelta(days=1)  # stats lag: through previous month
    yesterday = today - timedelta(days=1)
    flights_from = date(2024, 9, 1)
    with SessionLocal() as db:
        cities = db.scalars(select(City)).all()
        now = datetime.utcnow()
        if not s.fiingroup_key:
            db.execute(delete(VisitorStat).where(VisitorStat.source_id == "demo_stats"))
            for c in cities:
                rows = demo.daily_visitors(c.iata, date(2019, 1, 1), last_month)
                for m, (vi, vd) in demo.monthly_from_daily(rows).items():
                    for vt, v in (("international", vi), ("domestic", vd)):
                        db.add(VisitorStat(city_id=c.id, period_type="month", period=m, visitors_type=vt,
                                           value=round(v), is_estimate=c.tier != "full", source_id="demo_stats"))
            for m, v in demo.country_monthly(date(2019, 1, 1), last_month).items():
                db.add(VisitorStat(city_id=None, period_type="month", period=m, visitors_type="international",
                                   value=round(v), source_id="demo_stats"))
            db.get(Source, "demo_stats").last_success_at = now
        if not s.aerodatabox_key:
            db.execute(delete(FlightArrival).where(FlightArrival.source_id == "demo_flights"))
            for c in cities:
                if c.iata not in demo.ORIGIN_MIX:
                    continue  # partial cities: no flight feed yet
                rows = demo.daily_visitors(c.iata, flights_from, yesterday)
                for d, cc, n in demo.daily_flights(c.iata, rows):
                    if n:
                        db.add(FlightArrival(airport_iata=c.iata, date_hour=datetime(d.year, d.month, d.day),
                                             origin_country=cc, airline="*", flight_count=n, source_id="demo_flights"))
            db.get(Source, "demo_flights").last_success_at = now
        db.execute(delete(NewsEvent).where(NewsEvent.source_id == "demo_news"))
        ids = {c.iata: c.id for c in cities}
        for i, (iata, ago, typ, imp, tru, ten, sru, sen) in enumerate(demo.DEMO_NEWS):
            db.add(NewsEvent(published_at=datetime.combine(today - timedelta(days=ago), datetime.min.time()),
                             source_url=f"https://example.org/demo-news/{i}", source_name="Демо",
                             city_id=ids.get(iata) if iata else None, event_type=typ, impact_score=imp,
                             title_ru=tru, title_en=ten, summary_ru=sru, summary_en=sen, source_id="demo_news"))
        db.get(Source, "demo_news").last_success_at = now
        db.commit()
    log.info("demo data seeded through %s", yesterday)
