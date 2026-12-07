"""Reference + demo seeding. Idempotent: re-running replaces demo rows only."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select

from ..config import get_settings
from ..db import SessionLocal, init_db
from ..models import City, CityMarketShare, FlightArrival, Holiday, MarketArrival, NewsEvent, Signal, Source, VisitorStat
from . import demo, markets, reference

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
        if s.demo_mode:  # real uploads (CSV) override demo month by month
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
        if not s.aerodatabox_key and s.demo_mode:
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
        _seed_demo_signals(db, cities, yesterday, last_month, now)
        db.commit()
    log.info("demo data seeded through %s", yesterday)


DEMO_POLITICS = [
    # market, days_ago, type, impact, half_life, title_ru, title_en, summary_ru, summary_en
    ("RU", 6, "flights", 0.5, 30, "Новые чартеры из Сибири в Камрань на зиму", "New winter charters from Siberia to Cam Ranh",
     "Туроператоры добавили рейсы из Новосибирска и Иркутска в Камрань до апреля.",
     "Tour operators added Novosibirsk and Irkutsk flights to Cam Ranh until April."),
    ("KR", 10, "politics", -0.4, 21, "Корейские СМИ о росте цен на отдых во Вьетнаме", "Korean media on rising holiday prices in Vietnam",
     "Публикации о подорожании туров и сервисов снижают интерес части корейских туристов.",
     "Reports of pricier tours and services cool interest among some Korean travellers."),
    ("CN", 14, "visa", 0.3, 30, "Упрощение электронных виз для граждан Китая", "Simpler e-visas for Chinese citizens",
     "Срок оформления электронной визы сокращён до трёх рабочих дней.", "E-visa processing cut to three working days."),
]


def _seed_demo_signals(db, cities, yesterday, last_month, now):
    """Demo market arrivals, signals, shares and political events — only where no live data exists."""
    live = {k.split(":")[0] for (k,) in db.execute(select(Signal.key).where(~Signal.source_id.like("demo%")).distinct())}
    db.execute(delete(Signal).where(Signal.source_id == "demo_signals"))
    rows, truth = demo.demo_signals(date(2019, 1, 1), yesterday)
    db.bulk_insert_mappings(Signal, [dict(key=k, day=d, value=float(v), is_forecast=f, source_id="demo_signals")
                                     for k, d, v, f in rows if k.split(":")[0] not in live])
    if not db.scalar(select(MarketArrival.id).where(~MarketArrival.source_id.like("demo%")).limit(1)):
        db.execute(delete(MarketArrival).where(MarketArrival.source_id == "demo_market"))
        for m, tr in truth.items():
            agg: dict[date, float] = {}
            for d, v in tr.items():
                if d <= last_month:
                    k = date(d.year, d.month, 1)
                    agg[k] = agg.get(k, 0.0) + v
            db.bulk_insert_mappings(MarketArrival, [dict(scope="VN", market=m, period=k, value=round(v), source_id="demo_market")
                                                    for k, v in agg.items()])
    ids = {c.iata: c.id for c in cities}
    for iata, period, shares, note in markets.OFFICIAL_SHARES:
        for m, sh in shares.items():
            ex = db.scalar(select(CityMarketShare).filter_by(city_id=ids[iata], market=m, period=period))
            if not ex:
                db.add(CityMarketShare(city_id=ids[iata], market=m, period=period, share=sh, note=note))
    for i, (m, ago, typ, imp, hl, tru, ten, sru, sen) in enumerate(DEMO_POLITICS):
        db.add(NewsEvent(published_at=datetime.combine(yesterday - timedelta(days=ago), datetime.min.time()),
                         source_url=f"https://example.org/demo-politics/{i}", source_name="Демо", city_id=None,
                         event_type=typ, impact_score=imp, market=m, half_life_days=hl, title_ru=tru, title_en=ten,
                         summary_ru=sru, summary_en=sen, source_id="demo_news"))
    for sid in ("demo_signals", "demo_market"):
        db.get(Source, sid).last_success_at = now


def calibrate_demo() -> dict:
    """Until full official history is collected, scale the synthetic history to the official anchors we have
    (monthly values and year-to-date totals), so a few real months do not sit on top of a demo series of a
    different size. Ratios are medians over anchors per (scope, type) and per market. Real rows are untouched."""
    import numpy as np
    out = {}
    with SessionLocal() as db:
        def demo_rows(cid, vt):
            return db.scalars(select(VisitorStat).where(VisitorStat.city_id.is_(None) if cid is None else VisitorStat.city_id == cid,
                                                        VisitorStat.visitors_type == vt, VisitorStat.period_type == "month",
                                                        VisitorStat.source_id == "demo_stats")).all()
        keys = db.execute(select(VisitorStat.city_id, VisitorStat.visitors_type).where(~VisitorStat.source_id.like("demo%"))
                          .distinct()).all()
        for cid, vt in keys:
            demo = {r.period: r for r in demo_rows(cid, vt)}
            if not demo:
                continue
            ratios = []
            for r in db.scalars(select(VisitorStat).where(VisitorStat.city_id.is_(None) if cid is None else VisitorStat.city_id == cid,
                                                          VisitorStat.visitors_type == vt, ~VisitorStat.source_id.like("demo%"))):
                if r.period_type == "month" and r.period in demo and demo[r.period].value > 0:
                    ratios.append(r.value / demo[r.period].value)
                elif r.period_type == "ytd":
                    s_ = sum(demo[p].value for p in demo if p.year == r.period.year and p.month <= r.period.month)
                    if s_ > 0:
                        ratios += [r.value / s_] * 3  # a year-to-date total is worth several single months
            if ratios:
                k = float(np.median(ratios))
                for row in demo.values():
                    row.value = round(row.value * k)
                out[(cid, vt)] = round(k, 3)
        # markets: monthly anchors + year-to-date anchors
        for mk in {m for (m,) in db.execute(select(MarketArrival.market).where(~MarketArrival.source_id.like("demo%")).distinct())}:
            demo = {r.period: r for r in db.scalars(select(MarketArrival).where(MarketArrival.market == mk, MarketArrival.scope == "VN",
                                                                                MarketArrival.source_id == "demo_market"))}
            if not demo:
                continue
            ratios = []
            for r in db.scalars(select(MarketArrival).where(MarketArrival.market == mk, MarketArrival.scope == "VN",
                                                            ~MarketArrival.source_id.like("demo%"), MarketArrival.source_id != "nso_annual")):
                if r.source_id.endswith("_ytd"):
                    s_ = sum(demo[p].value for p in demo if p.year == r.period.year and p.month <= r.period.month)
                    if s_ > 0:
                        ratios.append(r.value / s_)
                elif r.period in demo and demo[r.period].value > 0:
                    ratios.append(r.value / demo[r.period].value)
            if ratios:
                k = float(np.median(ratios))
                for row in demo.values():
                    row.value = round(row.value * k)
                out[mk] = round(k, 3)
        db.commit()
    log.info("demo calibrated to official anchors: %s", out)
    return out
