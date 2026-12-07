"""AeroDataBox (RapidAPI) arrivals fetcher — ТЗ §3 №4.

Optional. Only the FREE Basic plan is used (400 units/month, no card): a hard budget stops calls at
AERODATABOX_MONTHLY_UNITS. At ~2 units per call that is ~190 calls a month, e.g. CXR, PQC, DAD with two
12-hour windows a day. Everything works without it (routes from Wikipedia + statistics).
Raw JSON goes to `raw/` (S3-compatible in prod), aggregates to `flight_arrival` per hour × origin country.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..config import get_settings
from ..db import SessionLocal
from ..models import City, FlightArrival, Source

log = logging.getLogger(__name__)
RAW_DIR = Path("raw/aerodatabox")


def _client() -> httpx.Client:
    """RapidAPI (default) or API.market (AERODATABOX_HOST=prod.api.market) — same endpoints, different auth."""
    s = get_settings()
    if "api.market" in s.aerodatabox_host:
        return httpx.Client(base_url=f"https://{s.aerodatabox_host}/api/v1/aedbx/aerodatabox",
                            headers={"x-api-market-key": s.aerodatabox_key or ""}, timeout=30)
    return httpx.Client(
        base_url=f"https://{s.aerodatabox_host}",
        headers={"X-RapidAPI-Key": s.aerodatabox_key or "", "X-RapidAPI-Host": s.aerodatabox_host},
        timeout=30,
    )


def fetch_window(iata: str, start: datetime, end: datetime) -> dict:
    """GET /flights/airports/iata/{iata}/{from}/{to} — local time window, max 12 h."""
    params = {"direction": "Arrival", "withCancelled": "false", "withCodeshared": "false", "withCargo": "false",
              "withPrivate": "false", "withLeg": "false"}
    path = f"/flights/airports/iata/{iata}/{start:%Y-%m-%dT%H:%M}/{end:%Y-%m-%dT%H:%M}"
    with _client() as c:
        r = c.get(path, params=params)
        r.raise_for_status()
        return r.json() if r.content else {"arrivals": []}


def aggregate(payload: dict) -> Counter:
    """(hour, origin_country, airline) -> flights. Codeshares are excluded at request level."""
    c: Counter = Counter()
    for f in payload.get("arrivals", []):
        mv = f.get("movement") or {}
        t = (mv.get("scheduledTime") or {}).get("local") or (mv.get("scheduledTime") or {}).get("utc")
        if not t:
            continue
        hour = datetime.fromisoformat(t[:16]).replace(minute=0)
        country = ((mv.get("airport") or {}).get("countryCode") or "??").upper()
        airline = ((f.get("airline") or {}).get("iata") or "*")[:8]
        c[(hour, country, airline)] += 1
    return c


UNITS_PER_CALL = 2  # FIDS endpoint tier; check the docs if AeroDataBox changes tiers


def _budget_file() -> Path:
    return Path("raw") / f"aerodatabox_units_{datetime.now():%Y%m}.txt"


def units_used() -> int:
    f = _budget_file()
    return int(f.read_text()) if f.exists() else 0


def _spend(n: int):
    f = _budget_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(str(units_used() + n))


def run(iata: str, hours_back: int = 12) -> int:
    s = get_settings()
    if not s.aerodatabox_key:
        log.info("aerodatabox: no key, skipped")
        return 0
    if units_used() + UNITS_PER_CALL > s.aerodatabox_monthly_units:
        log.warning("aerodatabox: free monthly budget reached (%s units), skipped until next month", units_used())
        return 0
    _spend(UNITS_PER_CALL)
    end = datetime.now().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=hours_back)
    with SessionLocal() as db:
        src = db.get(Source, "aerodatabox")
        try:
            payload = fetch_window(iata, start, end)
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            (RAW_DIR / f"{iata}_{start:%Y%m%d%H}.json").write_text(json.dumps(payload))
            rows = [dict(airport_iata=iata, date_hour=h, origin_country=cc, airline=al, flight_count=n,
                         source_id="aerodatabox") for (h, cc, al), n in aggregate(payload).items()]
            if rows and db.bind.dialect.name == "postgresql":
                stmt = pg_insert(FlightArrival).values(rows)
                stmt = stmt.on_conflict_do_update(index_elements=["airport_iata", "date_hour", "origin_country", "airline"],
                                                  set_={"flight_count": stmt.excluded.flight_count})
                db.execute(stmt)
            else:
                for r in rows:  # dev / sqlite: idempotent upsert
                    ex = db.scalar(select(FlightArrival).filter_by(airport_iata=iata, date_hour=r["date_hour"],
                                                                   origin_country=r["origin_country"], airline=r["airline"]))
                    if ex:
                        ex.flight_count = r["flight_count"]
                    else:
                        db.add(FlightArrival(**r))
            src.last_success_at = datetime.utcnow()
            db.commit()
            return len(rows)
        except Exception as e:  # keep last good data; UI shows stale/partial
            db.rollback()
            src.last_error_at, src.last_error = datetime.utcnow(), str(e)[:500]
            db.commit()
            log.exception("aerodatabox %s failed", iata)
            return 0


def due_airports(now: datetime | None = None) -> list[str]:
    """Free-tier schedule: the configured airports twice a day (00:05 and 12:05), each call = one 12-hour window.
    3 airports × 2 × 30 days × 2 units = 360 units < 400 free."""
    now = now or datetime.now()
    if now.hour not in (0, 12):
        return []
    return [a.strip() for a in get_settings().aerodatabox_airports.split(",") if a.strip()]
