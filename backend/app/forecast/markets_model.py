"""Signal layer on top of the Prophet baseline.

Prophet sees the city's own history: trend, seasonality, Vietnamese holidays. It cannot see *why*
next month differs from the usual pattern. This layer adds what moves each source market now:

    city forecast = baseline × (1 + intl_share × Σ_m mix_m · (e^{a_m(h)} − 1) + destination weather)

where a_m(h) is the expected deviation of market m from its usual growth over horizon h:

    a_m(h) = Σ_k β_k · z_{m,k} · r_k(h)  +  political/visa events (impact × e^{−age/half-life})

Signals z (all measured as "vs last year" or "vs normal", so seasonality is not double counted):
    search  — interest in the destination: Wikipedia pageviews in the market's language,
              last 4 weeks vs the same weeks last year (log); free stand-in for search trends
    temp    — weather at home vs normal, °C (last 2 weeks + 16-day forecast); colder → more trips
    fx      — home currency vs VND, vs a year ago (log); stronger → cheaper trip
    tone    — tone of the home media about Vietnam, last 30 days vs the yearly mean (GDELT)
    holiday — share of horizon days inside home holidays, this year minus same dates last year
              (lunar holidays move: Seollal, Chuseok)

β are fitted by ridge regression *towards priors* on monthly arrivals by market (NSO / Cục Du lịch):
y = market growth vs last year minus its trailing 12-month growth (the "surprise" the trend misses).
With little data the priors dominate; with more data the fit takes over. r_k(h) says how much each
signal still matters at 7 / 30 / 90 days (search leads by ~6 weeks, weather fades, FX persists).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import select

from ..ingest.markets import MARKETS, ORIGIN_HOLIDAYS, SEARCH_TERMS, place_name
from ..models import CityMarketShare, MarketArrival, NewsEvent, Signal

FEATURES = ["search", "temp", "fx", "tone", "holiday"]
PRIOR = {"search": 0.35, "temp": -0.010, "fx": 0.40, "tone": 0.03, "holiday": 0.30}
# prior scale = how sure we are about the prior (bigger → data moves it more easily)
PRIOR_SD = {"search": 0.15, "temp": 0.010, "fx": 0.35, "tone": 0.04, "holiday": 0.25}
RELEVANCE = {  # r_k(h)
    "search": {7: 0.3, 30: 1.0, 90: 0.6},
    "temp": {7: 1.0, 30: 0.8, 90: 0.35},
    "fx": {7: 0.6, 30: 1.0, 90: 1.0},
    "tone": {7: 1.0, 30: 0.8, 90: 0.5},
    "holiday": {7: 1.0, 30: 1.0, 90: 1.0},
}
CAP = 0.15  # |a_m| ≤ 15 %: the signal layer corrects the baseline, it never replaces it
EVENT_SCALE = 0.10  # impact 1.0 ≈ +10 % for that market while fresh


@dataclass
class Fit:
    beta: dict[str, float]
    resid_sd: float
    n: int
    r2: float | None
    prior_weight: float  # 0 = data only, 1 = priors only


@dataclass
class MarketOutlook:
    market: str
    mix: float  # share in the city's international arrivals
    mix_source: str  # official | flights | national
    a: dict[int, float] = field(default_factory=dict)  # horizon → log deviation
    parts: dict[int, dict[str, float]] = field(default_factory=dict)  # horizon → feature → contribution
    z: dict[str, float | None] = field(default_factory=dict)
    raw: dict[str, dict] = field(default_factory=dict)  # values for UI (e.g. search +18 % yoy, −4.2 °C)
    events: list[dict] = field(default_factory=list)


class SignalStore:
    def __init__(self, db):
        rows = db.execute(select(Signal.key, Signal.day, Signal.value, Signal.is_forecast, Signal.source_id)).all()
        self.obs: dict[str, pd.Series] = {}
        self.fc: dict[str, pd.Series] = {}
        self.demo: dict[str, bool] = {}
        self._idx: dict = {}
        df = pd.DataFrame(rows, columns=["key", "day", "value", "fc", "src"])
        if df.empty:
            return
        df["day"] = pd.to_datetime(df["day"])
        for (k, f), g in df.groupby(["key", "fc"]):
            (self.fc if f else self.obs)[k] = g.set_index("day")["value"].sort_index()
            self.demo[k] = bool(self.demo.get(k, False) or g["src"].str.startswith("demo").any())

    def get(self, key: str) -> pd.Series:
        return self.obs.get(key, pd.Series(dtype=float))

    def _arrays(self, key: str, with_fc: bool):
        """(day numbers, cumulative sum) — built once per key, then every window mean is two binary searches."""
        ck = (key, with_fc)
        if ck not in self._idx:
            s = self.get(key)
            if with_fc and key in self.fc:
                f = self.fc[key]
                s = pd.concat([s, f[f.index > (s.index.max() if len(s) else f.index.min() - pd.Timedelta(days=1))]])
            d = s.index.values.astype("datetime64[D]").astype(np.int64)
            self._idx[ck] = (d, np.concatenate([[0.0], np.cumsum(s.values.astype(float))]))
        return self._idx[ck]

    def window_mean(self, key: str, a: pd.Timestamp, b: pd.Timestamp, with_fc=False) -> float | None:
        if key not in self.obs and key not in self.fc:
            return None
        d, cs = self._arrays(key, with_fc)
        i = np.searchsorted(d, np.datetime64(a.date(), "D").astype(np.int64), "left")
        j = np.searchsorted(d, np.datetime64(b.date(), "D").astype(np.int64), "right")
        return float((cs[j] - cs[i]) / (j - i)) if j > i else None


def _holiday_frac(m: str, start: date, days: int) -> float:
    hs = [(a, b) for y in (start.year - 1, start.year, start.year + 1) for a, b in ORIGIN_HOLIDAYS[m](y)]
    ds = [start + timedelta(days=i) for i in range(days)]
    return sum(any(a <= d <= b for a, b in hs) for d in ds) / max(days, 1)


def features_at(st: SignalStore, m: str, t: pd.Timestamp, horizon: int = 30, iata: str | None = None, live=False) -> dict[str, float | None]:
    """Signal anomalies for market m as seen at time t (only data available before t, plus forecasts if live)."""
    z: dict[str, float | None] = {}
    eng = MARKETS[m]["search"]
    if eng:
        key = f"search:{m}:{iata}" if iata and f"search:{m}:{iata}" in st.obs else f"search:{m}:VN"
        now = st.window_mean(key, t - pd.Timedelta(days=28), t - pd.Timedelta(days=1))
        ly = st.window_mean(key, t - pd.Timedelta(days=28 + 364), t - pd.Timedelta(days=1 + 364))
        z["search"] = math.log(now / ly) if now and ly and now > 0 and ly > 0 else None
    else:
        z["search"] = None
    # vs last year: the baseline already carries last year's level, so only the difference moves the forecast
    tn = st.window_mean(f"wx:{m}:temp_anom", t - pd.Timedelta(days=14), t + pd.Timedelta(days=15) if live else t - pd.Timedelta(days=1), with_fc=live)
    tl = st.window_mean(f"wx:{m}:temp_anom", t - pd.Timedelta(days=14 + 364), t + pd.Timedelta(days=15 - 364) if live else t - pd.Timedelta(days=365))
    z["temp"] = None if tn is None else tn - (tl or 0.0)
    z["temp_now"] = tn
    fx_now = st.window_mean(f"fx:{m}", t - pd.Timedelta(days=7), t - pd.Timedelta(days=1))
    fx_ly = st.window_mean(f"fx:{m}", t - pd.Timedelta(days=372), t - pd.Timedelta(days=365))
    z["fx"] = math.log(fx_now / fx_ly) if fx_now and fx_ly else None
    recent = st.window_mean(f"news:{m}:tone", t - pd.Timedelta(days=30), t - pd.Timedelta(days=1))
    base = st.window_mean(f"news:{m}:tone", t - pd.Timedelta(days=395), t - pd.Timedelta(days=31))
    z["tone"] = float(recent - base) if recent is not None and base is not None else None
    d0 = t.date()
    z["holiday"] = _holiday_frac(m, d0, horizon) - _holiday_frac(m, d0 - timedelta(days=364), horizon)
    return z


TRENDING = ("search", "fx", "tone")


def surprise_features(st: SignalStore, m: str, t: pd.Timestamp, horizon: int = 30, iata: str | None = None, live=False) -> dict[str, float | None]:
    """Same features, but trending ones taken relative to their own last 6 months — consistent with the target
    (growth vs its trailing average) and with the Prophet baseline, which already carries the trend."""
    z = features_at(st, m, t, horizon, iata, live)
    for k in TRENDING:
        if z.get(k) is None:
            continue
        past = [features_at(st, m, t - pd.Timedelta(days=30 * i), horizon, iata).get(k) for i in range(1, 7)]
        past = [p for p in past if p is not None]
        z[f"{k}_level"] = z[k]
        z[k] = z[k] - float(np.mean(past)) if len(past) >= 3 else None
    return z


def fit_elasticities(db, st: SignalStore) -> Fit:
    """Pooled ridge towards priors on monthly market 'surprises' (post-COVID months only)."""
    rows = db.execute(select(MarketArrival.market, MarketArrival.period, MarketArrival.value, MarketArrival.source_id,
                             MarketArrival.id).where(MarketArrival.scope == "VN", ~MarketArrival.source_id.like("%_ytd"),
                                                     MarketArrival.source_id != "nso_annual")).all()
    X, y = [], []
    if rows:
        df = pd.DataFrame(rows, columns=["m", "p", "v", "src", "id"])
        df["prio"] = df["src"].str.startswith("demo").map({True: 0, False: 1})
        df = df.sort_values(["prio", "id"]).drop_duplicates(["m", "p"], keep="last")
        df["p"] = pd.to_datetime(df["p"])
        for m, g in df.groupby("m"):
            if m not in MARKETS:
                continue
            s = g.set_index("p")["v"].sort_index()
            g12 = np.log(s / s.shift(12))
            surprise = g12 - g12.rolling(12).mean().shift(1)
            for t, val in surprise.items():
                if t < pd.Timestamp("2024-01-01") or not np.isfinite(val):
                    continue
                z = surprise_features(st, m, t, horizon=int(t.days_in_month))
                X.append([z[k] if z[k] is not None else 0.0 for k in FEATURES])
                y.append(val)
    b0 = np.array([PRIOR[k] for k in FEATURES])
    if len(y) < 8:
        return Fit(dict(PRIOR), 0.08, len(y), None, 1.0)
    X, y = np.array(X), np.array(y)
    mu = X.mean(axis=0)
    Xc, yc = X - mu, y - y.mean()
    # ridge towards the prior: minimise |y − Xβ|² + Σ (σ²/τ_k²)(β_k − b0_k)²
    sigma2 = max(np.var(yc), 1e-4)
    L = np.diag([sigma2 / PRIOR_SD[k] ** 2 for k in FEATURES])
    beta = np.linalg.solve(Xc.T @ Xc + L, Xc.T @ yc + L @ b0)
    res = yc - Xc @ beta
    r2 = 1 - res.var() / max(yc.var(), 1e-9)
    data_info = np.trace(Xc.T @ Xc)
    pw = float(np.trace(L) / (np.trace(L) + data_info))
    return Fit({k: float(b) for k, b in zip(FEATURES, beta)}, float(res.std()), len(y), float(r2), pw)


def market_mix(db, city_id: int | None, iata: str, flights_by_country: pd.Series | None) -> tuple[dict[str, float], str]:
    """Share of each tracked market in the city's international arrivals.
    Priority: official provincial share → origin mix of international flights → national market mix."""
    if city_id is not None:
        last = db.execute(select(CityMarketShare.period).where(CityMarketShare.city_id == city_id)
                          .order_by(CityMarketShare.period.desc()).limit(1)).scalar()
        if last:
            rows = db.execute(select(CityMarketShare.market, CityMarketShare.share)
                              .where(CityMarketShare.city_id == city_id, CityMarketShare.period == last)).all()
            return {m: float(s) for m, s in rows if m in MARKETS}, "official"
    if flights_by_country is not None and len(flights_by_country):
        intl = flights_by_country.drop("VN", errors="ignore")
        tot = intl.sum()
        if tot > 0:
            mix: dict[str, float] = {}
            for m, cfg in MARKETS.items():
                mix[m] = float(sum(intl.get(cc, 0.0) for cc in cfg["origins"]) / tot)
            return {m: v for m, v in mix.items() if v > 0}, "flights"
    rows = db.execute(select(MarketArrival.market, MarketArrival.value, MarketArrival.period)
                      .where(MarketArrival.scope == "VN", ~MarketArrival.source_id.like("%_ytd"),
                             MarketArrival.source_id != "nso_annual")).all()
    if not rows:
        return {}, "none"
    df = pd.DataFrame(rows, columns=["m", "v", "p"])
    last12 = df[df["p"] > df["p"].max() - timedelta(days=365)]
    s = last12.groupby("m")["v"].sum()
    tot = s.sum() / 0.62  # national: tracked markets ≈ 62 % of international arrivals
    return {m: float(v / tot) for m, v in s.items() if m in MARKETS}, "national"


def _events(db, m: str, today: date) -> list[NewsEvent]:
    return list(db.scalars(select(NewsEvent).where(NewsEvent.market == m,
                                                   NewsEvent.published_at >= today - timedelta(days=120))))


def outlook(db, st: SignalStore, fit: Fit, mix: dict[str, float], mix_src: str, today: date, iata: str | None) -> list[MarketOutlook]:
    t = pd.Timestamp(today)
    out = []
    for m, share in sorted(mix.items(), key=lambda x: -x[1]):
        o = MarketOutlook(m, share, mix_src)
        z30 = surprise_features(st, m, t, 30, iata, live=True)
        o.z = z30
        evs = _events(db, m, today)
        ev_eff = 0.0
        for e in evs:
            age = (today - e.published_at.date()).days
            w = math.exp(-age / max(e.half_life_days, 1))
            ev_eff += EVENT_SCALE * e.impact_score * w
            o.events.append({"id": e.id, "date": e.published_at.strftime("%Y-%m-%d"), "type": e.event_type, "impact": e.impact_score,
                             "weight": round(w, 2), "title": {"ru": e.title_ru, "en": e.title_en, "vi": e.title_en},
                             "summary": {"ru": e.summary_ru, "en": e.summary_en, "vi": e.summary_en}, "demo": e.source_id.startswith("demo"),
                             "url": e.source_url, "source": e.source_name})
        for h in (7, 30, 90):
            z = z30 if h == 30 else {**z30, "holiday": _holiday_frac(m, today, h) - _holiday_frac(m, today - timedelta(days=364), h)}
            parts = {k: fit.beta[k] * z[k] * RELEVANCE[k][h] for k in FEATURES if z.get(k) is not None}
            parts["events"] = ev_eff * {7: 1.0, 30: 0.8, 90: 0.5}[h]
            a = float(np.clip(sum(parts.values()), -CAP, CAP))
            scale = a / sum(parts.values()) if sum(parts.values()) else 1.0
            o.a[h] = a
            o.parts[h] = {k: v * scale for k, v in parts.items()}
        s = st.get(f"search:{m}:{iata}") if iata and f"search:{m}:{iata}" in st.obs else st.get(f"search:{m}:VN")
        o.raw = {
            "search": {"yoy_pct": None if z30.get("search_level") is None else (math.exp(z30["search_level"]) - 1) * 100,
                       "shared": [x for x, c in MARKETS.items() if c["search"] == MARKETS[m]["search"] and x != m],
                       "accel_pct": None if z30["search"] is None else (math.exp(z30["search"]) - 1) * 100,
                       "term": SEARCH_TERMS.get(MARKETS[m]["search"] or "", {}).get(iata or "VN") if MARKETS[m]["search"] else None,
                       "engine": MARKETS[m]["search"], "spark": [float(x) for x in (s.resample("W").sum().iloc[-27:-1] if len(s) else s).values],
                       "demo": st.demo.get(f"search:{m}:{iata}", st.demo.get(f"search:{m}:VN", False))},
            "temp": {"anom_c": z30.get("temp_now"), "vs_ly_c": z30["temp"], "places": [place_name(p[0]) for p in MARKETS[m]["wx"]], "demo": st.demo.get(f"wx:{m}:temp_anom", False)},
            "fx": {"yoy_pct": None if z30.get("fx_level") is None else (math.exp(z30["fx_level"]) - 1) * 100, "ccy": MARKETS[m]["ccy"],
                   "demo": st.demo.get(f"fx:{m}", False)},
            "tone": {"delta": z30.get("tone_level"), "demo": st.demo.get(f"news:{m}:tone", False)},
            "holiday": {"delta_share": z30["holiday"]},
        }
        out.append(o)
    return out


def city_adjustment(outlooks: list[MarketOutlook], intl_share: float, rain_7d_mm: float | None, beach: bool, fit: Fit) -> dict[int, dict]:
    """Combine market outlooks into a multiplicative adjustment for each horizon + uncertainty to add."""
    res = {}
    for h in (7, 30, 90):
        intl = sum(o.mix * (math.exp(o.a[h]) - 1) for o in outlooks)
        rain = 0.0
        if beach and rain_7d_mm is not None:
            rain = -min(0.08, 0.002 * max(0.0, rain_7d_mm - 15)) * {7: 1.0, 30: 16 / 30, 90: 16 / 90}[h]
        pct = intl_share * intl + rain
        # uncertainty of the correction itself: half its size + a floor (Prophet's interval covers the baseline)
        sd = intl_share * sum(o.mix * abs(math.exp(o.a[h]) - 1) for o in outlooks) * 0.5 + abs(rain) * 0.5 + 0.005
        res[h] = {"pct": pct, "intl_part": intl_share * intl, "rain_part": rain, "sd": sd}
    return res
