"""Batch report builder: forecasts + aggregates → materialised JSON in `report_cache` (ТЗ §4, §7).

The online API only ever reads `report_cache`; nothing here runs on a user request.
One payload per scope holds all horizons and both languages, so the UI switches horizon/language
without another request.
"""
from __future__ import annotations

import logging
import math
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import func, select

from .config import get_settings
from .db import SessionLocal
from .forecast import model as fm
from .forecast.series import build_daily, daily_flights, flights_by_country, holidays_df, monthly_stats
from .i18n import LANGS, L, same
from .ingest.reference import COUNTRY_NAMES, HOLIDAY_VI, country_name
from .models import City, Forecast, Holiday, NewsEvent, ReportCache, Source
from .nlg import templates as T
from . import report_signals
from .events import engine as events
from . import catalog
from .models import MarketArrival
from .ingest.markets import MARKETS
from .forecast import markets_model as mm

BEACH = {"CXR", "PQC", "DAD", "VDO", "UIH"}

log = logging.getLogger(__name__)
WEEKDAYS = [("понедельник", "Monday"), ("вторник", "Tuesday"), ("среда", "Wednesday"), ("четверг", "Thursday"),
            ("пятница", "Friday"), ("суббота", "Saturday"), ("воскресенье", "Sunday")]
COVID_YEARS = {2020, 2021, 2022}


def _r(x, nd=0):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), nd) if nd else int(round(float(x)))


def _mode(m: pd.DataFrame) -> str:
    """demo / mixed / live — by where the last 24 months of statistics come from."""
    if m.empty or "demo" not in m:
        return "demo"
    d = m.tail(24)["demo"]
    return "demo" if d.all() else "live" if not d.any() else "mixed"


def _pct(a, b):
    return None if not b else (a / b - 1) * 100


def _window_sum(s: pd.Series, start: pd.Timestamp, days: int) -> float | None:
    idx = pd.date_range(start, periods=days, freq="D")
    v = s.reindex(idx)
    return None if v.isna().any() else float(v.sum())


def _normal(s: pd.Series, start: pd.Timestamp, days: int) -> float | None:
    """Mean of the same window over the last 3 non-COVID years."""
    vals = []
    for k in range(1, 6):
        st = start - pd.DateOffset(years=k)
        if st.year in COVID_YEARS:
            continue
        v = _window_sum(s, st, days)
        if v is not None:
            vals.append(v)
        if len(vals) == 3:
            break
    return float(np.mean(vals)) if len(vals) >= 2 else None


def _sources(db, kinds: set[str]) -> list[dict]:
    s = get_settings()
    out = []
    for src in db.scalars(select(Source)).all():
        if src.kind not in kinds:
            continue
        live_has_key = {"aerodatabox": s.aerodatabox_key}.get(src.id)
        if not src.is_demo and not src.last_success_at and not live_has_key:
            continue  # not connected
        out.append({"id": src.id, "name": src.name, "kind": src.kind, "demo": src.is_demo, **catalog.describe(src.id),
                    "updated_at": src.last_success_at.isoformat() + "Z" if src.last_success_at else None,
                    "error": bool(src.last_error_at and (not src.last_success_at or src.last_error_at > src.last_success_at))})
    return out


def _history(m: pd.DataFrame, col_total: str = "total"):
    monthly = [{"period": p.strftime("%Y-%m"), "international": _r(r["international"]), "domestic": _r(r["domestic"]),
                "total": _r(r[col_total]), "estimate": bool(r["is_estimate"]),
                "demo": bool(r.get("demo", False))} for p, r in m.iterrows()]
    annual = m.groupby(m.index.year)[[col_total]].sum()
    counts = m.groupby(m.index.year).size()
    full_years = [y for y in annual.index if counts[y] == 12]
    demo_n = m.groupby(m.index.year)["demo"].sum() if "demo" in m else counts * 0
    annual_list = [{"year": int(y), "total": _r(annual.loc[y, col_total]), "complete": bool(counts[y] == 12),
                    "months": int(counts[y]), "demo_months": int(demo_n[y])} for y in annual.index]
    cagr = None
    if 2019 in full_years and full_years[-1] > 2019:
        y1 = full_years[-1]
        cagr = {"from": 2019, "to": int(y1),
                "pct": _r(((annual.loc[y1, col_total] / annual.loc[2019, col_total]) ** (1 / (y1 - 2019)) - 1) * 100, 1)}
    last = m.index.max()
    ly = last - pd.DateOffset(years=1)
    yoy_month = _pct(m.loc[last, col_total], m.loc[ly, col_total]) if ly in m.index else None
    # heatmap month × year, deviation from the month's non-COVID mean
    years = sorted(set(m.index.year))
    normal_m = {mo: m[(m.index.month == mo) & ~m.index.year.isin(COVID_YEARS)][col_total].mean() for mo in range(1, 13)}
    grid = []
    for y in years:
        row = []
        for mo in range(1, 13):
            ts = pd.Timestamp(y, mo, 1)
            if ts in m.index:
                v = m.loc[ts, col_total]
                row.append({"v": _r(v), "dev": _r(_pct(v, normal_m[mo]), 1), "est": bool(m.loc[ts, "is_estimate"])})
            else:
                row.append(None)
        grid.append({"year": int(y), "months": row})
    overall = np.mean([v for v in normal_m.values() if v == v])
    seasonal_index = {mo: _r(normal_m[mo] / overall, 2) for mo in range(1, 13)}
    return {"monthly": monthly, "annual": annual_list, "cagr": cagr, "yoy_last_month": _r(yoy_month, 1),
            "last_period": last.strftime("%Y-%m")}, {"grid": grid, "index": seasonal_index}


def _chart(hist: pd.Series, res: fm.HorizonResult, h: int) -> dict:
    start = pd.Timestamp(res.start)
    if h == 90:
        gran, back = "week", 104
        # 7-day bins ending the day before the forecast; values = daily mean within the bin
        pts = []
        for k in range(back, 0, -1):
            a = start - pd.Timedelta(days=7 * k)
            win = hist.reindex(pd.date_range(a, periods=7, freq="D"))
            ly = hist.reindex(pd.date_range(a - pd.DateOffset(years=1), periods=7, freq="D"))
            pts.append({"t": a.strftime("%Y-%m-%d"), "actual": _r(win.mean()) if win.notna().all() else None,
                        "last_year": _r(ly.mean()) if ly.notna().all() else None})
        smp = res.samples
        for k in range(0, 13):
            a, b = k * 7, min(k * 7 + 7, h)
            if a >= h:
                break
            mean_s = smp[a:b].mean(axis=0)
            day0 = start + pd.Timedelta(days=a)
            ly = hist.reindex(pd.date_range(day0 - pd.DateOffset(years=1), periods=b - a, freq="D"))
            pts.append({"t": day0.strftime("%Y-%m-%d"), "forecast": _r(res.daily["yhat"][a:b].mean()),
                        "lo80": _r(np.percentile(mean_s, 10)), "hi80": _r(np.percentile(mean_s, 90)),
                        "lo95": _r(np.percentile(mean_s, 2.5)), "hi95": _r(np.percentile(mean_s, 97.5)),
                        "last_year": _r(ly.mean()) if ly.notna().all() else None, "partial": (b - a) < 7})
        # bridge: last actual point also starts the forecast line
        return {"granularity": gran, "unit": "per_day_avg", "today": start.strftime("%Y-%m-%d"), "points": pts}
    back = 56 if h == 7 else 120
    pts = []
    for d in pd.date_range(start - pd.Timedelta(days=back), start - pd.Timedelta(days=1), freq="D"):
        pts.append({"t": d.strftime("%Y-%m-%d"), "actual": _r(hist.get(d)),
                    "last_year": _r(hist.get(d - pd.DateOffset(years=1)))})
    # display only: 3-day centred smoothing of daily band edges (per-day sample percentiles are jittery)
    band = res.daily[["lo80", "hi80", "lo95", "hi95"]].rolling(3, center=True, min_periods=1).mean()
    for (_, r), (_, b) in zip(res.daily.iterrows(), band.iterrows()):
        r = r.copy()
        r[["lo80", "hi80", "lo95", "hi95"]] = b
        d = r["ds"]
        pts.append({"t": d.strftime("%Y-%m-%d"), "forecast": _r(r["yhat"]), "lo80": _r(r["lo80"]), "hi80": _r(r["hi80"]),
                    "lo95": _r(r["lo95"]), "hi95": _r(r["hi95"]), "last_year": _r(hist.get(d - pd.DateOffset(years=1)))})
    return {"granularity": "day", "unit": "per_day", "today": start.strftime("%Y-%m-%d"), "points": pts}


def _direction(yoy):
    if yoy is None:
        return "flat"
    return "up" if yoy > 3 else "down" if yoy < -3 else "flat"


def _news(db, city_id: int | None, limit=8):
    q = select(NewsEvent).order_by(NewsEvent.published_at.desc()).limit(limit)
    q = q.where((NewsEvent.city_id == city_id) | (NewsEvent.city_id.is_(None))) if city_id else q
    return [{"id": n.id, "date": n.published_at.strftime("%Y-%m-%d"), "type": n.event_type, "impact": n.impact_score,
             "title": {"ru": n.title_ru, "en": n.title_en, "vi": n.title_en}, "summary": {"ru": n.summary_ru, "en": n.summary_en, "vi": n.summary_en},
             "url": n.source_url, "source": n.source_name, "demo": n.source_id.startswith("demo_"),
             "market": n.market, "city_id": n.city_id}
            for n in db.scalars(q).all()]


def _festival_news(db, city_id: int | None, today: date) -> list[dict]:
    """Festival news of the last 60 days for the events block (the article text may carry the event date)."""
    q = (select(NewsEvent).where(NewsEvent.event_type == "festival", NewsEvent.published_at >= today - timedelta(days=60))
         .order_by(NewsEvent.published_at.desc()).limit(40))
    if city_id:
        q = q.where(NewsEvent.city_id == city_id)
    return [{"id": n.id, "date": n.published_at.strftime("%Y-%m-%d"), "type": n.event_type, "impact": n.impact_score,
             "title": {"ru": n.title_ru, "en": n.title_en, "vi": n.title_en}, "summary": {"ru": n.summary_ru, "en": n.summary_en, "vi": n.summary_en},
             "url": n.source_url, "source": n.source_name, "demo": n.source_id.startswith("demo_")} for n in db.scalars(q).all()]


def _attach_events(db, payload: dict, scope: str, city_id: int | None, today: date) -> None:
    """Events and expected inflow (+ one «что делать» line for the biggest event of each horizon)."""
    block = events.city_events(scope, today, payload, (payload.get("markets") or {}).get("items"), _festival_news(db, city_id, today))
    payload["happenings"] = block
    if payload.get("kpis") is not None:
        payload["kpis"]["events_ahead_30"] = block["by_horizon"]["30"]["high"]
    for h, hz in (payload.get("horizons") or {}).items():
        ev = events.big_event(block, h)
        if ev:
            for l in LANGS:
                recs = hz["recommendations"][l]
                hz["recommendations"][l] = (recs[:1] + [T.event_tip(ev, l)] + recs[1:])[:4]


def _forecast_block(db, scope: str, name: dict, hist: pd.Series, hol: pd.DataFrame, today: date,
                    top_origin=None, bad_weather=False, run_backtest=True) -> tuple[dict, list[Forecast]]:
    df = pd.DataFrame({"ds": hist.index, "y": hist.values})
    m, meta, refit = _model_for(db, scope, df, hol, today, run_backtest)
    names = {h.key: (h.name_ru, h.name_en, HOLIDAY_VI.get(h.key, h.name_en)) for h in db.scalars(select(Holiday)).all()}
    res = fm.predict_horizons(m, df["ds"].max(), names)
    mape = {h: meta["blend"].get(str(h), float("nan")) for h in fm.HORIZONS} if meta else {h: float("nan") for h in fm.HORIZONS}
    weights = {h: meta["weights"].get(str(h), 1.0) for h in fm.HORIZONS} if meta else {h: 1.0 for h in fm.HORIZONS}
    ledger = _ledger(db, scope, hist, today)
    out, rows = {}, []
    for h, r in res.items():
        fm.calibrate(r, mape[h])
        fm.blend_into(r, hist, weights[h])
        start = pd.Timestamp(r.start)
        ly = _window_sum(hist, start - pd.DateOffset(years=1), h)
        normal = _normal(hist, start, h)
        yoy = _pct(r.point, ly)
        vsn = _pct(r.point, normal)
        direction = _direction(yoy)
        low = bool(mape[h] == mape[h] and mape[h] > fm.MAPE_WARN)
        wk = r.daily.assign(wd=r.daily["ds"].dt.weekday).groupby("wd")["yhat"].mean()
        pw = int(wk.idxmax()) if len(wk) else None
        peak = pw if pw is not None and h >= 7 else None
        drivers = [{**d, "pct": _r(d["pct"], 1)} for d in r.drivers]
        out[str(h)] = {
            "start": r.start.isoformat(), "end": (r.start + timedelta(days=h - 1)).isoformat(),
            "point": _r(r.point), "lo80": _r(r.lo80), "hi80": _r(r.hi80), "lo95": _r(r.lo95), "hi95": _r(r.hi95),
            "halfwidth_pct": _r((r.hi80 - r.lo80) / 2 / max(r.point, 1) * 100, 1),
            "last_year": _r(ly), "normal": _r(normal), "yoy_pct": _r(yoy, 1), "vs_normal_pct": _r(vsn, 1),
            "direction": direction, "verdict": {l: T.verdict(direction, l) for l in LANGS},
            "drivers": drivers,
            "reliability": {"mape": _r(mape[h], 1), "low": low, "threshold": fm.MAPE_WARN, "calibrated": r.calibrated,
                            "ensemble": {"prophet": _r(weights[h], 2), "snaive": _r(1 - weights[h], 2)},
                            "live_mape": ledger.get(h, {}).get("mape"), "live_n": ledger.get(h, {}).get("n", 0),
                            "model_refit": refit},
            "summary": {l: T.summary(name, h, r.point, yoy, vsn, drivers, low, l) for l in LANGS},
            "recommendations": {l: T.recommendations(direction, yoy, drivers, top_origin, bad_weather, peak, l)
                                for l in LANGS},
            "peak_weekday": peak,
            "text_kind": "template",
            "chart": _chart(hist, r, h),
        }
        rows.append(Forecast(scope=scope, target_date=r.start, horizon_days=h, point_forecast=r.point,
                             lower_80=r.lo80, upper_80=r.hi80, lower_95=r.lo95, upper_95=r.hi95,
                             model_version=fm.MODEL_VERSION, mape=None if mape[h] != mape[h] else mape[h],
                             drivers_json={"drivers": drivers}))
    return out, rows


def _fingerprint(df: pd.DataFrame) -> str:
    """Changes only when *published* history changes (monthly totals), not with the daily nowcast tail."""
    import hashlib
    monthly = df.set_index("ds")["y"].resample("MS").sum().round(-2)
    return hashlib.sha1(monthly.iloc[:-2].to_json().encode()).hexdigest()


REFIT_DAYS = 7


def _model_for(db, scope: str, df: pd.DataFrame, hol: pd.DataFrame, today: date, run_backtest: bool):
    """Reuse the fitted model while published data is unchanged and it is < 7 days old.
    Refit (+ backtest) otherwise. Returns (model, meta, refitted?)."""
    from .models import ModelCache
    fp = _fingerprint(df)
    mc = db.get(ModelCache, scope)
    fresh = mc and mc.fingerprint == fp and (datetime.utcnow() - mc.fitted_at.replace(tzinfo=None)).days < REFIT_DAYS
    if fresh and (mc.meta.get("blend") or not run_backtest):
        return fm.from_json(mc.model_json), mc.meta, False
    m = fm.fit(df, hol)
    meta = {}
    if run_backtest:
        bt = fm.backtest(df, hol)
        meta = {"mape": {k: {str(h): v for h, v in d.items()} for k, d in bt["mape"].items()},
                "weights": {str(h): v for h, v in bt["weights"].items()}, "blend": {str(h): v for h, v in bt["blend"].items()}}
    mc = mc or ModelCache(scope=scope)
    mc.fingerprint, mc.model_json, mc.meta, mc.fitted_at = fp, fm.to_json(m), meta, datetime.utcnow()
    db.merge(mc)
    db.flush()
    return m, meta, True


def _elasticities(db, st) -> "mm.Fit":
    """Signal sensitivities are fitted on monthly market data: refit weekly or when that data changes."""
    import hashlib
    from .models import MarketArrival, ModelCache
    rows = db.execute(select(func.count(MarketArrival.id), func.max(MarketArrival.period), func.sum(MarketArrival.value))).one()
    fp = hashlib.sha1(repr(rows).encode()).hexdigest()
    mc = db.get(ModelCache, "ELAST")
    if mc and mc.fingerprint == fp and (datetime.utcnow() - mc.fitted_at.replace(tzinfo=None)).days < REFIT_DAYS:
        return mm.Fit(**mc.meta)
    fit = mm.fit_elasticities(db, st)
    mc = mc or ModelCache(scope="ELAST")
    mc.fingerprint, mc.model_json, mc.fitted_at = fp, "", datetime.utcnow()
    mc.meta = {"beta": fit.beta, "resid_sd": fit.resid_sd, "n": fit.n, "r2": fit.r2, "prior_weight": fit.prior_weight}
    db.merge(mc)
    db.flush()
    return fit


def _ledger(db, scope: str, hist: pd.Series, today: date) -> dict[int, dict]:
    """Live accuracy: past forecasts whose window has fully happened, compared with what happened.
    The honest number to show once it has enough points; it also flags model drift early."""
    out: dict[int, dict] = {}
    rows = db.execute(select(Forecast.horizon_days, Forecast.target_date, Forecast.point_forecast)
                      .where(Forecast.scope == scope, Forecast.target_date >= today - timedelta(days=400))).all()
    errs: dict[int, list[float]] = {}
    for h, start, point in rows:
        if start + timedelta(days=h) > today - timedelta(days=1):
            continue
        a = _window_sum(hist, pd.Timestamp(start), h)
        if a:
            errs.setdefault(h, []).append(abs(point - a) / a * 100)
    for h, e in errs.items():
        out[h] = {"mape": _r(float(np.mean(e)), 1), "n": len(e)}
    return out


def _save(db, scope: str, payload: dict, forecasts: list[Forecast]):
    for f in forecasts:
        ex = db.scalar(select(Forecast).filter_by(scope=f.scope, target_date=f.target_date,
                                                  horizon_days=f.horizon_days, model_version=f.model_version))
        if ex:
            db.delete(ex)
            db.flush()
        db.add(f)
    rc = db.get(ReportCache, scope) or ReportCache(scope=scope)
    rc.payload, rc.built_at = payload, datetime.utcnow()
    db.merge(rc)
    db.commit()


def build_city(db, city: City, today: date, run_backtest=True, st=None, fit=None) -> dict:
    s = get_settings()
    name = {"ru": city.name_ru, "en": city.name_en, "vi": city.name_vi}
    m = monthly_stats(db, city.id)
    payload = {
        "scope": city.iata, "kind": "city",
        "city": {"iata": city.iata, "name": name, "province": city.province, "lat": city.lat, "lon": city.lon,
                 "tier": city.tier},
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "data_mode": _mode(m),
        "stale_after_hours": s.stale_hours_forecast,
        "sources": _sources(db, {"stats", "flights", "news", "holidays", "signals"}),
        "news": _news(db, city.id),
    }
    if m.empty:
        payload["state"] = "empty"
        return payload
    history, season = _history(m)
    payload["history"], payload["seasonality"] = history, season
    hist_df = build_daily(db, city.iata, today)
    hist = hist_df.set_index("ds")["y"]
    fl = daily_flights(db, city.iata)
    flights = None
    by = None
    if len(fl):
        y = pd.Timestamp(today - timedelta(days=1))
        def tot(days, shift=0):
            idx = pd.date_range(y - pd.Timedelta(days=days - 1) - pd.DateOffset(years=shift), periods=days, freq="D")
            v = fl.reindex(idx)
            return None if v.isna().all() else float(v.fillna(0).sum())
        by = flights_by_country(db, city.iata, today - timedelta(days=30))
        total30 = by.sum()
        intl = by.drop("VN", errors="ignore")
        countries = [{"code": cc, "name": country_name(cc),
                      "flights": _r(n), "share": _r(n / total30 * 100, 1)} for cc, n in by.head(9).items()]
        flights = {
            "daily": [{"t": d.strftime("%Y-%m-%d"), "flights": _r(v)} for d, v in fl[fl.index > y - pd.Timedelta(days=90)].items()],
            "by_country_30d": countries,
            "totals": {str(d): {"flights": _r(tot(d)), "yoy_pct": _r(_pct(tot(d) or 0, tot(d, 1)), 1)} for d in (7, 30, 90)},
            "international_share_30d": _r(intl.sum() / max(total30, 1) * 100, 1),
            "updated_to": y.strftime("%Y-%m-%d"),
        }
        top = intl.idxmax() if len(intl) else None
        top_origin = {"name": country_name(top), "share": float(intl.max() / max(intl.sum(), 1) * 100)} if top in COUNTRY_NAMES else None
    else:
        top_origin = None
    payload["flights"] = flights
    # KPIs
    ytd = pd.Timestamp(today - timedelta(days=1))
    last30 = _window_sum(hist, ytd - pd.Timedelta(days=29), 30)
    ly30 = _window_sum(hist, ytd - pd.Timedelta(days=29) - pd.DateOffset(years=1), 30)
    recent_news = [n for n in payload["news"] if n["date"] >= (today - timedelta(days=30)).isoformat() and abs(n["impact"]) >= 0.3]
    payload["kpis"] = {
        "yoy_30d_pct": _r(_pct(last30, ly30), 1) if last30 and ly30 else None,
        "seasonal_index": season["index"][today.month],
        "airport_7d_yoy_pct": flights["totals"]["7"]["yoy_pct"] if flights else None,
        "events_30d": len(recent_news),
        "last_30d": _r(last30),
    }
    if city.tier != "full" or not len(fl):
        _attach_events(db, payload, city.iata, city.id, today)
        payload["state"] = "partial"
        payload["partial_reason"] = L("Для города пока нет авиаданных — показываем только статистику (оценка по провинции). Прогноз появится после подключения аэропорта.",
                                      "No flight data for this city yet — statistics only (provincial estimate). The forecast appears once the airport is connected.",
                                      "Thành phố này chưa có dữ liệu chuyến bay — hiện chỉ có số liệu thống kê (ước tính theo tỉnh). Dự báo sẽ có khi sân bay được kết nối.")
        return payload
    bad_weather = any(n["type"] == "weather" and n["impact"] < 0 for n in recent_news)
    hol = holidays_df(db, city.id)
    payload["horizons"], rows = _forecast_block(db, city.iata, name, hist, hol, today, top_origin, bad_weather, run_backtest)
    if st is not None and fit is not None:
        last12 = m.tail(12)
        intl_share = float(last12["international"].sum() / max(last12["total"].sum(), 1))
        report_signals.apply(payload, db, st, fit, today, city.iata, city.id, by, intl_share,
                             beach=city.iata in BEACH)
        for f_row in rows:  # store the adjusted totals
            hz = payload["horizons"][str(f_row.horizon_days)]
            f_row.point_forecast, f_row.lower_80, f_row.upper_80 = hz["point"], hz["lo80"], hz["hi80"]
            f_row.lower_95, f_row.upper_95 = hz["lo95"], hz["hi95"]
            f_row.drivers_json = {"drivers": hz["drivers"], "signals": hz.get("signal_drivers", [])}
    _attach_events(db, payload, city.iata, city.id, today)
    payload["state"] = "ok"
    payload["_forecast_rows"] = rows
    return payload


def _market_years(db) -> list[dict]:
    """Yearly international arrivals by source market (national), real sources over demo per month."""
    rows = db.execute(select(MarketArrival.market, MarketArrival.period, MarketArrival.value, MarketArrival.source_id)
                      .where(MarketArrival.scope == "VN", ~MarketArrival.source_id.like("%_ytd"))).all()
    if not rows:
        return []
    df = pd.DataFrame(rows, columns=["m", "p", "v", "src"])
    df["prio"] = (~df["src"].str.startswith("demo")).astype(int)
    df = df.sort_values("prio").drop_duplicates(["m", "p"], keep="last")
    df["y"] = pd.to_datetime(df["p"]).dt.year
    out = []
    for code, g in df.groupby("m"):
        cfg = MARKETS.get(code, {})
        yrs = g.groupby("y").agg(v=("v", "sum"), n=("v", "size"), real=("prio", "sum"))
        out.append({"code": code, "name": country_name(code),
                    "years": [{"year": int(y), "total": _r(r.v), "months": int(r.n), "demo": bool(r.real == 0)} for y, r in yrs.iterrows()]})
    out.sort(key=lambda x: -(x["years"][-1]["total"] if x["years"] else 0))
    return out


def build_country(db, today: date, city_payloads: dict[str, dict], run_backtest=True, st=None, fit=None) -> dict:
    s = get_settings()
    name = {"ru": "Вьетнам", "en": "Vietnam", "vi": "Việt Nam"}
    m = monthly_stats(db, None)
    history, season = _history(m, "international")
    hist = build_daily(db, "VN", today).set_index("ds")["y"]
    hol = holidays_df(db, None)
    horizons, rows = _forecast_block(db, "VN", name, hist, hol, today, None, False, run_backtest)
    cities = []
    for iata, p in city_payloads.items():
        mon = p.get("history", {}).get("monthly", [])
        if not mon:
            continue
        last12 = mon[-12:]
        prev12 = mon[-24:-12]
        tot = sum(x["total"] for x in last12)
        ptot = sum(x["total"] for x in prev12) if len(prev12) == 12 else None
        cities.append({"iata": iata, "name": p["city"]["name"], "tier": p["city"]["tier"], "last_12m": tot,
                       "yoy_pct": _r(_pct(tot, ptot), 1) if ptot else None,
                       "spark": [x["total"] for x in last12], "estimate": any(x["estimate"] for x in last12)})
    cities.sort(key=lambda c: -c["last_12m"])
    payload = {
        "scope": "VN", "kind": "country", "city": {"iata": "VN", "name": name, "tier": "full"},
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "data_mode": _mode(m),
        "stale_after_hours": s.stale_hours_forecast,
        "sources": _sources(db, {"stats", "holidays", "signals"}),
        "metric": "international",
        "history": {**history, "by_market": _market_years(db)}, "seasonality": season, "horizons": horizons, "top_cities": cities[:10],
        "news": _news(db, None, 6), "state": "ok",
        "kpis": {"yoy_last_month_pct": history["yoy_last_month"], "seasonal_index": season["index"][today.month],
                 "cities_tracked": len(cities), "full_cities": sum(1 for c in cities if c["tier"] == "full")},
    }
    if st is not None and fit is not None:
        report_signals.apply(payload, db, st, fit, today, None, None, None, 1.0, beach=False)
    _attach_events(db, payload, "VN", None, today)
    payload["_forecast_rows"] = rows
    return payload


def city_index(payloads: dict[str, dict]) -> list[dict]:
    """Landing page data: one row per city with a heat value for the map."""
    out = []
    for iata, p in payloads.items():
        mon = p.get("history", {}).get("monthly", [])
        h30 = (p.get("horizons") or {}).get("30")
        heat = h30["vs_normal_pct"] if h30 else (p.get("history") or {}).get("yoy_last_month")
        out.append({
            "iata": iata, "name": p["city"]["name"], "province": p["city"]["province"], "lat": p["city"]["lat"],
            "lon": p["city"]["lon"], "tier": p["city"]["tier"], "state": p.get("state"),
            "spark": [x["total"] for x in mon[-12:]],
            "forecast_30d": h30["point"] if h30 else None, "yoy_pct": h30["yoy_pct"] if h30 else None,
            "direction": h30["direction"] if h30 else None, "heat_pct": heat,
            "last_12m": sum(x["total"] for x in mon[-12:]) if mon else None,
        })
    out.sort(key=lambda c: (c["tier"] != "full", -(c["last_12m"] or 0)))
    return out


def _upcoming(payloads: dict[str, dict], days: str = "30") -> list[dict]:
    """Landing teaser: the biggest events of the next 30 days across all cities (a nationwide one listed once)."""
    seen: dict[str, dict] = {}
    for iata, p in payloads.items():
        if iata in ("VN", "INDEX") or iata.startswith("M-"):
            continue
        for e in (p.get("happenings") or {}).get("items", []):
            if days not in e["horizons"] or e["kind"] == "market_holiday" or e["level"] not in ("high", "very_high"):
                continue
            k = f"{e['key']}:{e['start']}"
            row = seen.setdefault(k, {k2: e[k2] for k2 in ("id", "key", "kind", "name", "when", "start", "end", "level",
                                                          "significance", "in_forecast", "confidence")} | {"cities": [], "extra": 0})
            row["cities"].append({"iata": iata, "name": p["city"]["name"]})
            if e.get("inflow") and not e["in_forecast"]:
                row["extra"] += max(e["inflow"]["extra"], 0)
    out = sorted(seen.values(), key=lambda x: (x["start"], -x["significance"]))
    return out[:8]


def rebuild_all(today: date | None = None, run_backtest: bool = True) -> dict[str, dict]:
    today = today or date.today()
    payloads: dict[str, dict] = {}
    with SessionLocal() as db:
        st = mm.SignalStore(db)
        fit = _elasticities(db, st)
        log.info("signal layer: n=%s r2=%s prior_weight=%.2f beta=%s", fit.n, fit.r2, fit.prior_weight,
                 {k: round(v, 3) for k, v in fit.beta.items()})
        for c in db.scalars(select(City).where(City.active)).all():
            log.info("building %s", c.iata)
            p = build_city(db, c, today, run_backtest, st, fit)
            rows = p.pop("_forecast_rows", [])
            _save(db, c.iata, p, rows)
            payloads[c.iata] = p
        log.info("building VN")
        vn = build_country(db, today, payloads, run_backtest, st, fit)
        rows = vn.pop("_forecast_rows", [])
        _save(db, "VN", vn, rows)
        idx = {"scope": "INDEX", "generated_at": datetime.utcnow().isoformat() + "Z", "cities": city_index(payloads),
               "country": {"forecast_30d": vn["horizons"]["30"]["point"], "yoy_pct": vn["horizons"]["30"]["yoy_pct"],
                           "direction": vn["horizons"]["30"]["direction"]},
               "data_mode": vn["data_mode"]}
        payloads["VN"] = vn
        from . import report_markets
        mkts = {}
        for code in MARKETS:
            log.info("building market %s", code)
            mp = report_markets.build_market(db, code, today, payloads, st)
            _save(db, mp["scope"], mp, [])
            mkts[code] = mp
            payloads[mp["scope"]] = mp
        idx["markets"] = report_markets.market_index(mkts)
        idx["upcoming"] = _upcoming(payloads)
        _save(db, "INDEX", idx, [])
        payloads["INDEX"] = idx
    return payloads
