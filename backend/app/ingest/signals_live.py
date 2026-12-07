"""Live fetchers for the signal layer. Each `parse_*` is pure (tested on documented sample payloads);
each `fetch_*` does the HTTP call and writes `signal` rows. Failures never break the batch: the last
good values stay, the source gets last_error, and the UI shows «часть источников».

| key                         | source                         | auth                      | cadence |
|-----------------------------|--------------------------------|---------------------------|---------|
| wx:{M}:temp_anom            | Open-Meteo archive + forecast  | none (free) / apikey (commercial) | daily |
| wx:{IATA}:rain              | Open-Meteo forecast 16 d       | same                      | daily |
| fx:{M}                      | Bank of Russia XML_daily       | none                      | daily |
| search:{M}:{IATA}           | Yandex Wordstat / NAVER API HUB| API key                   | weekly |
| news:{M}:tone / news:{M}:vol| GDELT DOC 2.0 timelines        | none                      | daily |
"""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

import httpx
import numpy as np
from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal
from ..models import City, Signal, Source
from .markets import GDELT_SOURCE, MARKETS, SEARCH_TERMS

log = logging.getLogger(__name__)
UA = {"User-Agent": "traffic.mbar.vn/1.0 (+https://traffic.mbar.vn/about)"}


# ── helpers ─────────────────────────────────────────────
def upsert(db, key: str, rows: list[tuple[date, float]], source_id: str, is_forecast=False) -> int:
    n = 0
    for d, v in rows:
        if v is None or v != v:
            continue
        ex = db.scalar(select(Signal).filter_by(key=key, day=d, is_forecast=is_forecast))
        if ex:
            ex.value, ex.source_id = float(v), source_id
        else:
            db.add(Signal(key=key, day=d, value=float(v), is_forecast=is_forecast, source_id=source_id))
            n += 1
    return n


def _mark(db, source_id: str, err: Exception | None = None):
    src = db.get(Source, source_id)
    if not src:
        return
    if err:
        src.last_error_at, src.last_error = datetime.utcnow(), str(err)[:500]
    else:
        src.last_success_at = datetime.utcnow()


# ── Open-Meteo ──────────────────────────────────────────
def _om_hosts() -> tuple[str, str, dict]:
    key = get_settings().open_meteo_key
    if key:
        return "https://customer-api.open-meteo.com", "https://customer-archive-api.open-meteo.com", {"apikey": key}
    return "https://api.open-meteo.com", "https://archive-api.open-meteo.com", {}


def parse_open_meteo_daily(payload: dict, var: str) -> list[tuple[date, float]]:
    d = payload.get("daily", {})
    return [(date.fromisoformat(t), v) for t, v in zip(d.get("time", []), d.get(var, [])) if v is not None]


def temp_anomaly(series: list[tuple[date, float]], climatology: dict[int, float]) -> list[tuple[date, float]]:
    """Daily temperature minus the day-of-year normal, smoothed over 7 days."""
    out = []
    vals = [(d, v - climatology.get(d.timetuple().tm_yday, v)) for d, v in series]
    for i, (d, _) in enumerate(vals):
        w = [x for _, x in vals[max(0, i - 6): i + 1]]
        out.append((d, float(np.mean(w))))
    return out


def fetch_weather(days_back: int = 30) -> int:
    fc_host, ar_host, extra = _om_hosts()
    n = 0
    with SessionLocal() as db, httpx.Client(timeout=40, headers=UA) as c:
        try:
            for m, cfg in MARKETS.items():
                agg: dict[date, float] = {}
                for _, lat, lon, w in cfg["wx"]:
                    clim = _climatology(c, ar_host, extra, lat, lon)
                    past = c.get(f"{ar_host}/v1/archive", params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_mean",
                                 "start_date": (date.today() - timedelta(days=days_back)).isoformat(),
                                 "end_date": (date.today() - timedelta(days=2)).isoformat(), "timezone": "auto", **extra}).json()
                    fut = c.get(f"{fc_host}/v1/forecast", params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_mean",
                                "forecast_days": 16, "timezone": "auto", **extra}).json()
                    series = parse_open_meteo_daily(past, "temperature_2m_mean") + parse_open_meteo_daily(fut, "temperature_2m_mean")
                    for d, v in temp_anomaly(series, clim):
                        agg[d] = agg.get(d, 0.0) + w * v
                today = date.today()
                n += upsert(db, f"wx:{m}:temp_anom", [(d, v) for d, v in agg.items() if d < today], "open_meteo")
                n += upsert(db, f"wx:{m}:temp_anom", [(d, v) for d, v in agg.items() if d >= today], "open_meteo", True)
            for city in db.scalars(select(City).where(City.tier == "full")):
                fut = c.get(f"{fc_host}/v1/forecast", params={"latitude": city.lat, "longitude": city.lon,
                            "daily": "precipitation_sum", "forecast_days": 16, "timezone": "auto", **extra}).json()
                n += upsert(db, f"wx:{city.iata}:rain", parse_open_meteo_daily(fut, "precipitation_sum"), "open_meteo", True)
            _mark(db, "open_meteo")
        except Exception as e:
            _mark(db, "open_meteo", e)
            log.exception("open-meteo failed")
        db.commit()
    return n


_CLIM_CACHE: dict[tuple, dict[int, float]] = {}


def _climatology(c: httpx.Client, ar_host: str, extra: dict, lat: float, lon: float) -> dict[int, float]:
    """Day-of-year mean temperature 2015–2024 (ERA5), cached per point."""
    k = (lat, lon)
    if k not in _CLIM_CACHE:
        p = c.get(f"{ar_host}/v1/archive", params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_mean",
                  "start_date": "2015-01-01", "end_date": "2024-12-31", "timezone": "auto", **extra}).json()
        by: dict[int, list[float]] = {}
        for d, v in parse_open_meteo_daily(p, "temperature_2m_mean"):
            by.setdefault(d.timetuple().tm_yday, []).append(v)
        _CLIM_CACHE[k] = {doy: float(np.mean(v)) for doy, v in by.items()}
    return _CLIM_CACHE[k]


# ── Bank of Russia FX (has RUB per unit for KRW, CNY, KZT, JPY, VND …) ──
def parse_cbr(xml_text: str) -> dict[str, float]:
    """Returns RUB per 1 unit of each currency."""
    root = ET.fromstring(xml_text)
    out = {"RUB": 1.0}
    for v in root.findall("Valute"):
        code = v.findtext("CharCode")
        nominal = float(v.findtext("Nominal"))
        value = float(v.findtext("Value").replace(",", "."))
        out[code] = value / nominal
    return out


def vnd_per_unit(rates: dict[str, float]) -> dict[str, float]:
    """VND per 1 unit of the market currency (cross via RUB). TWD is not quoted by CBR → USD proxy."""
    vnd = rates.get("VND")
    if not vnd:
        return {}
    out = {}
    for m, cfg in MARKETS.items():
        ccy = cfg["ccy"] if cfg["ccy"] in rates else "USD"
        out[m] = rates[ccy] / vnd
    return out


def fetch_fx(days: int = 7) -> int:
    n = 0
    with SessionLocal() as db, httpx.Client(timeout=30, headers=UA) as c:
        try:
            for k in range(days):
                d = date.today() - timedelta(days=k)
                r = c.get("https://www.cbr.ru/scripts/XML_daily.asp", params={"date_req": d.strftime("%d/%m/%Y")})
                r.raise_for_status()
                for m, v in vnd_per_unit(parse_cbr(r.content.decode("windows-1251"))).items():
                    n += upsert(db, f"fx:{m}", [(d, v)], "cbr")
            _mark(db, "cbr")
        except Exception as e:
            _mark(db, "cbr", e)
            log.exception("cbr failed")
        db.commit()
    return n


# ── Search interest ─────────────────────────────────────
def parse_wordstat(payload: dict) -> list[tuple[date, float]]:
    return [(datetime.fromisoformat(r["date"].replace("Z", "+00:00")).date(), float(r["count"])) for r in payload.get("results", [])]


def parse_naver(payload: dict) -> dict[str, list[tuple[date, float]]]:
    return {r["title"]: [(date.fromisoformat(x["period"]), float(x["ratio"])) for x in r.get("data", [])]
            for r in payload.get("results", [])}


def fetch_search(weeks: int = 60) -> int:
    s = get_settings()
    n = 0
    end = date.today() - timedelta(days=(date.today().weekday() + 2) % 7)  # last Saturday
    start = end - timedelta(weeks=weeks) + timedelta(days=1)  # a Sunday
    with SessionLocal() as db, httpx.Client(timeout=40, headers=UA) as c:
        if s.yandex_cloud_api_key and s.yandex_folder_id:
            try:
                for m in [k for k, v in MARKETS.items() if v["search"] == "wordstat"]:
                    region = {"RU": "225", "KZ": "159"}[m]  # Wordstat region ids: Russia, Kazakhstan
                    for iata, phrase in SEARCH_TERMS["wordstat"].items():
                        r = c.post("https://searchapi.api.cloud.yandex.net/v2/wordstat/dynamics",
                                   headers={"Authorization": f"Api-Key {s.yandex_cloud_api_key}"},
                                   json={"phrase": phrase, "period": "PERIOD_WEEKLY", "regions": [region],
                                         "fromDate": f"{start}T00:00:00Z", "toDate": f"{end}T00:00:00Z", "folderId": s.yandex_folder_id})
                        r.raise_for_status()
                        n += upsert(db, f"search:{m}:{iata}", parse_wordstat(r.json()), "wordstat")
                _mark(db, "wordstat")
            except Exception as e:
                _mark(db, "wordstat", e)
                log.exception("wordstat failed")
        if s.naver_api_key:
            try:
                cid, secret = s.naver_api_key.split(":", 1)  # NAVER_API_KEY="<client id>:<client secret>"
                terms = list(SEARCH_TERMS["naver"].items())
                for i in range(0, len(terms), 5):  # ≤5 keyword groups per call
                    chunk = terms[i:i + 5]
                    r = c.post("https://naverapihub.apigw.ntruss.com/search-trend/v1/search",
                               headers={"X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": secret},
                               json={"startDate": start.isoformat(), "endDate": end.isoformat(), "timeUnit": "week",
                                     "keywordGroups": [{"groupName": iata, "keywords": [kw]} for iata, kw in chunk]})
                    r.raise_for_status()
                    for iata, rows in parse_naver(r.json()).items():
                        n += upsert(db, f"search:KR:{iata}", rows, "naver")
                _mark(db, "naver")
            except Exception as e:
                _mark(db, "naver", e)
                log.exception("naver failed")
        db.commit()
    return n


# ── GDELT: how a market's own media writes about Vietnam ─
def parse_gdelt_timeline(payload: dict) -> list[tuple[date, float]]:
    tl = payload.get("timeline", [])
    if not tl:
        return []
    out = []
    for p in tl[0].get("data", []):
        out.append((datetime.strptime(p["date"][:8], "%Y%m%d").date(), float(p["value"])))
    return out


def fetch_gdelt(days: int = 90) -> int:
    n = 0
    with SessionLocal() as db, httpx.Client(timeout=60, headers=UA) as c:
        try:
            for m, fips in GDELT_SOURCE.items():
                q = f'(vietnam OR "nha trang" OR "phu quoc" OR "da nang") sourcecountry:{fips}'
                for mode, key in (("TimelineTone", "tone"), ("TimelineVolRaw", "vol")):
                    r = c.get("https://api.gdeltproject.org/api/v2/doc/doc",
                              params={"query": q, "mode": mode, "format": "json", "timespan": f"{days}d", "timelinesmooth": 7})
                    r.raise_for_status()
                    n += upsert(db, f"news:{m}:{key}", parse_gdelt_timeline(r.json()), "gdelt")
            _mark(db, "gdelt")
        except Exception as e:
            _mark(db, "gdelt", e)
            log.exception("gdelt failed")
        db.commit()
    return n


def fetch_all() -> dict[str, int]:
    out = {"fx": fetch_fx(), "gdelt": fetch_gdelt(), "search": fetch_search()}
    if get_settings().signals_live_keyless or get_settings().open_meteo_key:
        out["weather"] = fetch_weather()
    return out
