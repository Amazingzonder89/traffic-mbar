"""Live fetchers for the signal layer — free sources only, no keys, commercial use allowed.

| key                    | source                                              | licence / terms                    | cadence | requests/day |
|------------------------|-----------------------------------------------------|------------------------------------|---------|--------------|
| wx:{M}:temp_anom       | NASA POWER daily (obs) + MET Norway (9-day forecast) | NASA open data; MET CC BY 4.0      | daily   | ~2 per point |
| wx:{IATA}:rain         | MET Norway Locationforecast                         | CC BY 4.0 (credit «MET Norway»)    | daily   | 1 per city   |
| fx:{M}                 | Bank of Russia XML_daily                            | public                             | daily   | 1            |
| search:{M}:{IATA}      | Wikimedia Pageviews API (per-article, daily)        | CC0                                | daily   | ~1 per title |
| routes:{IATA}:{M}      | Wikipedia airport page, «Airlines and destinations» | CC BY-SA                           | weekly  | 1 per airport|
| news:{M}:tone          | GDELT DOC 2.0                                        | free, attribution                  | daily   | 1 per market |

Every `parse_*` is pure and unit-tested on documented payloads. Every fetch goes through http.get
(cache, revalidation, per-host pacing, backoff). A failing source never breaks the batch: the last
good values stay, the source gets last_error and the UI shows «часть источников».
"""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import numpy as np
from sqlalchemy import select

from ..db import SessionLocal
from ..models import City, Signal, Source
from . import http
from .markets import AIRPORT_WIKI, DEST_EN_TITLE, GDELT_SOURCE, MARKETS, ROUTE_CITIES, SEARCH_TERMS

log = logging.getLogger(__name__)
NORMALS_DIR = Path("raw/normals")


# ── helpers ─────────────────────────────────────────────
def upsert(db, key: str, rows: list[tuple[date, float]], source_id: str, is_forecast=False) -> int:
    n = 0
    existing = {d: s for d, s in db.execute(select(Signal.day, Signal).where(Signal.key == key, Signal.is_forecast == is_forecast)).all()}
    for d, v in rows:
        if v is None or v != v:
            continue
        ex = existing.get(d)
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


def _run(source_id: str, fn) -> int:
    with SessionLocal() as db:
        try:
            n = fn(db)
            _mark(db, source_id)
        except Exception as e:  # noqa: BLE001
            db.rollback()
            _mark(db, source_id, e)
            log.exception("%s failed", source_id)
            n = 0
        db.commit()
    return n


# ── Weather: NASA POWER (observed + normals) and MET Norway (forecast) ──
def parse_power_daily(payload: dict, param: str = "T2M") -> list[tuple[date, float]]:
    vals = payload.get("properties", {}).get("parameter", {}).get(param, {})
    return [(datetime.strptime(k, "%Y%m%d").date(), float(v)) for k, v in sorted(vals.items()) if v is not None and v > -900]


def parse_met_daily(payload: dict) -> dict[date, dict[str, float]]:
    """MET Locationforecast compact → per-day mean temperature (°C) and precipitation sum (mm), UTC days."""
    acc: dict[date, dict[str, list[float]]] = {}
    for ts in payload.get("properties", {}).get("timeseries", []):
        d = datetime.fromisoformat(ts["time"].replace("Z", "+00:00")).date()
        data = ts.get("data", {})
        a = acc.setdefault(d, {"t": [], "p": []})
        t = data.get("instant", {}).get("details", {}).get("air_temperature")
        if t is not None:
            a["t"].append(float(t))
        p1 = data.get("next_1_hours", {}).get("details", {}).get("precipitation_amount")
        p6 = data.get("next_6_hours", {}).get("details", {}).get("precipitation_amount")
        # hourly steps carry next_1_hours; from ~day 3 steps are 6-hourly and carry next_6_hours
        if p1 is not None:
            a["p"].append(float(p1))
        elif p6 is not None:
            a["p"].append(float(p6))
    return {d: {"temp": float(np.mean(v["t"])) if v["t"] else float("nan"), "precip": float(np.sum(v["p"]))}
            for d, v in acc.items()}


def _normals(lat: float, lon: float) -> dict[int, float]:
    """Day-of-year mean temperature 2001–2020 from NASA POWER, fetched once per point and kept on disk forever."""
    f = NORMALS_DIR / f"{lat:.2f}_{lon:.2f}.json"
    if f.exists():
        import json
        return {int(k): v for k, v in json.loads(f.read_text()).items()}
    p = http.get("https://power.larc.nasa.gov/api/temporal/daily/point",
                 {"parameters": "T2M", "community": "RE", "latitude": lat, "longitude": lon,
                  "start": "20010101", "end": "20201231", "format": "JSON"}, ttl=10 ** 9, timeout=120)
    by: dict[int, list[float]] = {}
    for d, v in parse_power_daily(p):
        by.setdefault(min(d.timetuple().tm_yday, 365), []).append(v)
    # smooth over ±7 days so one odd year does not make a bumpy normal
    raw = {k: float(np.mean(v)) for k, v in by.items()}
    norm = {k: float(np.mean([raw[((k - 1 + j) % 365) + 1] for j in range(-7, 8) if ((k - 1 + j) % 365) + 1 in raw])) for k in raw}
    import json
    NORMALS_DIR.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(norm))
    return norm


def fetch_weather(days_back: int = 30) -> int:
    def job(db):
        n = 0
        today = date.today()
        for m, cfg in MARKETS.items():
            obs: dict[date, float] = {}
            fc: dict[date, float] = {}
            for _, lat, lon, w in cfg["wx"]:
                norm = _normals(lat, lon)
                p = http.get("https://power.larc.nasa.gov/api/temporal/daily/point",
                             {"parameters": "T2M", "community": "RE", "latitude": lat, "longitude": lon,
                              "start": (today - timedelta(days=days_back)).strftime("%Y%m%d"),
                              "end": today.strftime("%Y%m%d"), "format": "JSON"}, ttl=12 * 3600)
                for d, v in parse_power_daily(p):
                    obs[d] = obs.get(d, 0.0) + w * (v - norm.get(min(d.timetuple().tm_yday, 365), v))
                met = http.get("https://api.met.no/weatherapi/locationforecast/2.0/compact",
                               {"lat": round(lat, 2), "lon": round(lon, 2)}, ttl=3 * 3600)
                for d, x in parse_met_daily(met).items():
                    if d >= today and x["temp"] == x["temp"]:
                        fc[d] = fc.get(d, 0.0) + w * (x["temp"] - norm.get(min(d.timetuple().tm_yday, 365), x["temp"]))
            n += upsert(db, f"wx:{m}:temp_anom", sorted(obs.items()), "nasa_power")
            n += upsert(db, f"wx:{m}:temp_anom", sorted(fc.items()), "met_norway", True)
        for city in db.scalars(select(City).where(City.tier == "full")):
            met = http.get("https://api.met.no/weatherapi/locationforecast/2.0/compact",
                           {"lat": round(city.lat, 2), "lon": round(city.lon, 2)}, ttl=3 * 3600)
            n += upsert(db, f"wx:{city.iata}:rain", [(d, x["precip"]) for d, x in parse_met_daily(met).items() if d >= today],
                        "met_norway", True)
        _mark(db, "nasa_power")
        return n
    return _run("met_norway", job)


# ── FX: Bank of Russia ──────────────────────────────────
def parse_cbr(xml_text: str) -> dict[str, float]:
    """Returns RUB per 1 unit of each currency."""
    root = ET.fromstring(xml_text)
    out = {"RUB": 1.0}
    for v in root.findall("Valute"):
        code = v.findtext("CharCode")
        out[code] = float(v.findtext("Value").replace(",", ".")) / float(v.findtext("Nominal"))
    return out


def vnd_per_unit(rates: dict[str, float]) -> dict[str, float]:
    """VND per 1 unit of the market currency (cross via RUB). TWD is not quoted by CBR → USD proxy."""
    vnd = rates.get("VND")
    if not vnd:
        return {}
    return {m: rates[cfg["ccy"] if cfg["ccy"] in rates else "USD"] / vnd for m, cfg in MARKETS.items()}


def fetch_fx(days: int = 7) -> int:
    def job(db):
        n = 0
        for k in range(days):
            d = date.today() - timedelta(days=k)
            if db.scalar(select(Signal.id).where(Signal.key == "fx:RU", Signal.day == d)):
                continue  # already have it — no request
            txt = http.get("https://www.cbr.ru/scripts/XML_daily.asp", {"date_req": d.strftime("%d/%m/%Y")},
                           ttl=24 * 3600, as_text=True, encoding="windows-1251")
            for m, v in vnd_per_unit(parse_cbr(txt)).items():
                n += upsert(db, f"fx:{m}", [(d, v)], "cbr")
        return n
    return _run("cbr", job)


# ── Interest: Wikipedia pageviews ───────────────────────
_TITLES: dict[tuple[str, str], str] = {}


def wiki_title(lang: str, iata: str) -> str | None:
    """Exact article title in `lang` via English langlinks (cached for a month), fallback to SEARCH_TERMS.
    Returns None when neither source knows a title — the caller then skips that destination."""
    k = (lang, iata)
    if k in _TITLES:
        return _TITLES[k]
    title = SEARCH_TERMS.get(lang, {}).get(iata)
    try:
        r = http.get("https://en.wikipedia.org/w/api.php", {"action": "query", "titles": DEST_EN_TITLE[iata],
                     "prop": "langlinks", "lllang": lang, "redirects": 1, "format": "json", "formatversion": 2}, ttl=30 * 86400)
        ll = r["query"]["pages"][0].get("langlinks", [])
        if ll:
            title = ll[0]["title"]
    except Exception:  # noqa: BLE001
        pass
    if title:  # never cache a miss: a transient langlinks failure must not stick for the whole process
        _TITLES[k] = title
    return title


def parse_pageviews(payload: dict) -> list[tuple[date, float]]:
    return [(datetime.strptime(i["timestamp"][:8], "%Y%m%d").date(), float(i["views"])) for i in payload.get("items", [])]


def fetch_interest(days: int = 800) -> int:
    """Daily human pageviews (agent=user) of each destination article in each market's language.
    One request per (language, article) — shared editions (ru: RU+KZ, zh: CN+TW) are fetched once.
    First run backfills ~2 years (needed for «vs last year»); later runs ask only for the missing days."""
    def job(db):
        n = got = 0
        misses: list[str] = []
        end = date.today() - timedelta(days=1)
        by_lang: dict[str, list[str]] = {}
        for m, cfg in MARKETS.items():
            by_lang.setdefault(cfg["search"], []).append(m)
        for lang, mkts in by_lang.items():
            for iata in DEST_EN_TITLE:
                keys = [f"search:{m}:{iata}" for m in mkts]
                lasts = [db.scalar(select(Signal.day).where(Signal.key == k, ~Signal.source_id.like("demo%"))
                                   .order_by(Signal.day.desc()).limit(1)) for k in keys]
                start = min((l + timedelta(days=1)) if l else end - timedelta(days=days) for l in lasts)
                if start > end:
                    continue
                title = wiki_title(lang, iata)
                if not title:  # no article title for this language — skip, do not break the batch
                    log.warning("wikipedia: no %s title for %s, skipped", lang, iata)
                    misses.append(f"{lang}:{iata}")
                    continue
                url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia.org/"
                       f"all-access/user/{quote(title.replace(' ', '_'), safe='')}/daily/{start:%Y%m%d}00/{end:%Y%m%d}00")
                try:
                    rows = parse_pageviews(http.get(url, ttl=6 * 3600))
                except Exception as e:  # noqa: BLE001  one missing article must not cost us the other ten
                    log.warning("wikipedia: %s (%s/%s) failed: %s", title, lang, iata, e)
                    misses.append(f"{lang}:{iata}")
                    continue
                got += 1
                for k in keys:
                    n += upsert(db, k, rows, "wikipedia")
        if misses and not got:  # we tried and every single one failed — that is a real failure
            raise RuntimeError("ни одна статья не прочитана: " + ", ".join(misses[:12]))
        if misses:
            log.warning("wikipedia: %d of %d articles missing (%s)", len(misses), len(misses) + got, ", ".join(misses[:12]))
        return n
    return _run("wikipedia", job)


# ── Routes: airport page on Wikipedia ───────────────────
def parse_routes(wikitext: str) -> dict[str, int]:
    """Count airline–city pairs per origin market in the «Airlines and destinations» passenger table."""
    m = re.search(r"==+\s*Airlines and destinations\s*==+(.*?)(?:\n==[^=]|\Z)", wikitext, re.S)
    sec = m.group(1) if m else wikitext
    cargo = re.search(r"===+\s*Cargo\s*===+", sec)
    if cargo:
        sec = sec[:cargo.start()]
    counts = {k: 0 for k in ROUTE_CITIES}
    sec = "\n".join(l for l in sec.splitlines() if not l.lstrip().startswith(("|}", "{|", "!", "|+")))
    for row in sec.split("\n|-"):
        cells = [c for c in re.split(r"\n\s*\||\|\|", row) if c.strip() and not c.strip().startswith("=")]
        if len(cells) < 2:
            continue
        dest = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", cells[-1]).lower()
        dest = re.sub(r"'''[^']*'''|<[^>]+>|\{\{[^}]*\}\}", " ", dest)
        for city in re.split(r",|\n", dest):
            c = city.strip()
            for mk, kws in ROUTE_CITIES.items():
                if any(k in c for k in kws):
                    counts[mk] += 1
                    break
    return counts


def fetch_routes() -> int:
    def job(db):
        n = 0
        monday = date.today() - timedelta(days=date.today().weekday())
        for iata, page in AIRPORT_WIKI.items():
            r = http.get("https://en.wikipedia.org/w/api.php", {"action": "parse", "page": page, "prop": "wikitext",
                         "format": "json", "formatversion": 2, "redirects": 1}, ttl=7 * 86400)
            for m, cnt in parse_routes(r["parse"]["wikitext"]).items():
                n += upsert(db, f"routes:{iata}:{m}", [(monday, cnt)], "wikipedia")
        return n
    return _run("wikipedia", job)


# ── GDELT: how a market's own media writes about Vietnam ─
def parse_gdelt_timeline(payload: dict) -> list[tuple[date, float]]:
    tl = payload.get("timeline", [])
    return [(datetime.strptime(p["date"][:8], "%Y%m%d").date(), float(p["value"])) for p in (tl[0].get("data", []) if tl else [])]


def fetch_gdelt(days: int = 90) -> int:
    def job(db):
        n = got = 0
        busy: list[str] = []
        stop = False
        for m, fips in GDELT_SOURCE.items():
            q = f'(vietnam OR "nha trang" OR "phu quoc" OR "da nang") sourcecountry:{fips}'
            if stop:  # GDELT said «too many requests»: leave the rest for the next run, do not hold the job up
                busy.append(m)
                continue
            try:
                # one retry only: GDELT throttles for many minutes, waiting here would block the whole daily job
                r = http.get("https://api.gdeltproject.org/api/v2/doc/doc",
                             {"query": q, "mode": "TimelineTone", "format": "json", "timespan": f"{days}d", "timelinesmooth": 7},
                             ttl=12 * 3600, timeout=60, retries=1)
            except http.SourceBusy as e:
                log.warning("gdelt %s throttled, rest left for the next run: %s", m, e)
                busy.append(m)
                stop = True
                continue
            except Exception as e:  # noqa: BLE001
                log.warning("gdelt %s failed: %s", m, e)
                busy.append(m)
                continue
            got += 1
            n += upsert(db, f"news:{m}:tone", parse_gdelt_timeline(r), "gdelt")
        if not got:
            raise RuntimeError("источник ограничивает частоту запросов, данные подтянутся при следующем запуске "
                               f"({', '.join(busy)})")
        return n
    return _run("gdelt", job)


def fetch_all(weekly: bool | None = None) -> dict[str, int]:
    weekly = date.today().weekday() == 0 if weekly is None else weekly
    out = {"fx": fetch_fx(), "interest": fetch_interest(), "gdelt": fetch_gdelt(), "weather": fetch_weather()}
    if weekly:
        out["routes"] = fetch_routes()
    return out
