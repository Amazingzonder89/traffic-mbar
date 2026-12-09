"""Online API (ТЗ §7). Reads only `report_cache` (+ Redis in front). Never calls external APIs."""
from __future__ import annotations

import json
import time
from collections import defaultdict, deque
from datetime import datetime

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from ..config import get_settings
from ..db import SessionLocal
from ..models import City, ReportCache

settings = get_settings()
app = FastAPI(title="traffic.mbar.vn API", version="1.0.0")
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                   allow_methods=["GET", "POST"], allow_headers=["*"])

try:
    import redis

    _redis = redis.Redis.from_url(settings.redis_url, decode_responses=True) if settings.redis_url else None
except Exception:  # pragma: no cover
    _redis = None

_hits: dict[str, deque] = defaultdict(deque)


def guard(request: Request, x_api_key: str | None = Header(default=None)) -> str:
    """API key + 60 req/min per key (Redis if available, in-process window otherwise)."""
    keys = settings.api_key_set
    key = x_api_key or request.query_params.get("api_key") or ""
    if keys and key not in keys:
        raise HTTPException(401, "invalid API key")
    ident = key or (request.client.host if request.client else "anon")
    limit = settings.rate_limit_per_min
    if _redis:
        k = f"rl:{ident}:{int(time.time() // 60)}"
        n = _redis.incr(k)
        _redis.expire(k, 70)
        if n > limit:
            raise HTTPException(429, "rate limit")
    else:
        q, now = _hits[ident], time.time()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, "rate limit")
        q.append(now)
    return ident


def _load(scope: str) -> dict:
    ck = f"report:{scope}"
    if _redis:
        try:
            raw = _redis.get(ck)
            if raw:
                return json.loads(raw)
        except Exception:
            pass
    with SessionLocal() as db:
        rc = db.get(ReportCache, scope)
        if not rc:
            raise HTTPException(404, f"no report for {scope}")
        payload = rc.payload
    if _redis:
        try:
            _redis.setex(ck, settings.report_ttl_s, json.dumps(payload, ensure_ascii=False))
        except Exception:
            pass
    return payload


def _cache(resp: Response, ttl: int):
    resp.headers["Cache-Control"] = f"public, max-age={ttl}, stale-while-revalidate={ttl * 6}"


def _slice(p: dict, horizon: str, lang: str) -> dict:
    """horizon=all|7|30|90, lang=all|ru|en|vi — the UI asks for 'all' to switch without refetching."""
    p = dict(p)
    if horizon != "all" and "horizons" in p:
        if horizon not in p["horizons"]:
            raise HTTPException(400, "horizon must be 7, 30 or 90")
        p["horizons"] = {horizon: p["horizons"][horizon]}
    if lang in ("ru", "en", "vi"):
        def pick(o):
            if isinstance(o, dict):
                if set(o.keys()) >= {"ru", "en"} and all(isinstance(v, (str, list)) for v in o.values()):
                    return o.get(lang) or o["en"]
                return {k: pick(v) for k, v in o.items()}
            if isinstance(o, list):
                return [pick(v) for v in o]
            return o
        p = pick(p)
    return p


@app.get("/health")
def health():
    return {"ok": True, "time": datetime.utcnow().isoformat() + "Z"}


@app.get("/v1/cities")
def cities(resp: Response, _=Depends(guard)):
    _cache(resp, settings.report_ttl_s)
    return _load("INDEX")


@app.get("/v1/report/country")
def report_country(resp: Response, horizon: str = Query("all"), lang: str = Query("all"), _=Depends(guard)):
    _cache(resp, settings.report_ttl_s)
    return _slice(_load("VN"), horizon, lang)


@app.get("/v1/market/{code}")
def report_market(code: str, resp: Response, lang: str = Query("all"), _=Depends(guard)):
    """One source market (RU, KR, CN, KZ, JP, TW): weather, interest, FX, media tone, holidays, news, cities."""
    _cache(resp, settings.report_ttl_s)
    return _slice(_load(f"M-{code.upper()[:2]}"), "all", lang)


@app.get("/v1/events/{scope}")
def events(scope: str, resp: Response, lang: str = Query("all"), _=Depends(guard)):
    """Events in the city (or VN) for the next 120 days: dates, significance, expected inflow."""
    _cache(resp, settings.report_ttl_s)
    p = _load(scope.upper())
    return _slice({"scope": p["scope"], "happenings": p.get("happenings")}, "all", lang)


@app.get("/v1/report/{city_iata}")
def report_city(city_iata: str, resp: Response, horizon: str = Query("30"), lang: str = Query("ru"), _=Depends(guard)):
    _cache(resp, settings.report_ttl_s)
    return _slice(_load(city_iata.upper()), horizon, lang)


@app.get("/v1/forecast/{city_iata}")
def forecast(city_iata: str, resp: Response, lang: str = Query("ru"), _=Depends(guard)):
    _cache(resp, settings.forecast_ttl_s)
    p = _load(city_iata.upper())
    if "horizons" not in p:
        raise HTTPException(404, "no forecast for this city yet")
    hz = {h: {k: v[k] for k in ("start", "end", "point", "lo80", "hi80", "lo95", "hi95", "yoy_pct", "direction",
                                 "verdict", "reliability")} for h, v in p["horizons"].items()}
    return _slice({"scope": p["scope"], "city": p["city"], "generated_at": p["generated_at"],
                   "data_mode": p["data_mode"], "horizons": hz}, "all", lang)


@app.get("/v1/compare")
def compare(resp: Response, cities: str = Query(..., description="HAN,SGN,DAD"), lang: str = Query("all"),
            _=Depends(guard)):
    codes = [c.strip().upper() for c in cities.split(",") if c.strip()][:3]
    if len(codes) < 2:
        raise HTTPException(400, "choose 2–3 cities")
    _cache(resp, settings.report_ttl_s)
    out = []
    for c in codes:
        p = _load(c)
        out.append({"scope": c, "city": p["city"], "state": p.get("state"), "kpis": p.get("kpis"),
                    "history": {"monthly": p.get("history", {}).get("monthly", [])[-36:],
                                "cagr": p.get("history", {}).get("cagr")},
                    "horizons": {h: {k: v[k] for k in ("point", "lo80", "hi80", "yoy_pct", "vs_normal_pct", "direction")}
                                 for h, v in (p.get("horizons") or {}).items()},
                    "flights": (p.get("flights") or {}).get("totals")})
    return _slice({"cities": out, "note": {"ru": "Методики подсчёта по городам различаются — сравнивайте динамику (индекс), а не абсолютные значения.",
                                            "en": "Counting methods differ between cities — compare dynamics (index), not absolute values.",
                                            "vi": "Mỗi thành phố có cách tính khác nhau — hãy so sánh xu hướng (chỉ số), không so sánh giá trị tuyệt đối."}},
                  "all", lang)


@app.get("/v1/news/{city_iata}")
def news(city_iata: str, resp: Response, lang: str = Query("all"), _=Depends(guard)):
    _cache(resp, settings.report_ttl_s)
    p = _load(city_iata.upper())
    return _slice({"scope": p["scope"], "news": p.get("news", [])}, "all", lang)


@app.get("/v1/sources")
def sources(resp: Response, _=Depends(guard)):
    """Every data source with link, licence, schedule and status, the feeds read, and the recent news archive."""
    from .. import catalog
    from ..db import SessionLocal

    _cache(resp, settings.report_ttl_s)
    with SessionLocal() as db:
        return catalog.sources_page(db)


@app.post("/v1/admin/refresh")
def admin_refresh(x_admin_token: str | None = Header(default=None), _=Depends(guard)):
    if not settings.api_key_set or x_admin_token not in settings.api_key_set:
        raise HTTPException(403, "admin token required")
    from ..tasks import rebuild_reports

    try:
        job = rebuild_reports.delay()
        return {"queued": True, "task_id": job.id}
    except Exception as e:  # no broker in dev
        raise HTTPException(503, f"queue unavailable: {e}")


@app.post("/v1/admin/stats/upload")
async def admin_stats_upload(file: UploadFile = File(...), dry_run: bool = Query(False), rebuild: bool = Query(True),
                             x_admin_token: str | None = Header(default=None), _=Depends(guard)):
    """Monthly official statistics as CSV (template: backend/templates/stats_template.csv)."""
    if not settings.api_key_set or x_admin_token not in settings.api_key_set:
        raise HTTPException(403, "admin token required")
    from ..ingest.stats_csv import import_csv

    rep = import_csv((await file.read()).decode("utf-8"), dry_run=dry_run)
    queued = False
    if rep.written and rebuild and not dry_run:
        try:
            from ..tasks import rebuild_reports

            rebuild_reports.delay()
            queued = True
        except Exception:
            pass
    return {"rows": rep.rows, "written": rep.written, "errors": rep.errors, "warnings": rep.warnings, "rebuild_queued": queued}


@app.get("/v1/signals/{scope}")
def signals(scope: str, resp: Response, lang: str = Query("all"), _=Depends(guard)):
    """Market mix, per-market outlook and risk for a city or VN (the signal layer of the report)."""
    _cache(resp, settings.report_ttl_s)
    p = _load(scope.upper())
    return _slice({"scope": p["scope"], "markets": p.get("markets"), "risk": p.get("risk"),
                   "adjustment": {h: v.get("signal_adjustment") for h, v in (p.get("horizons") or {}).items()}}, "all", lang)
