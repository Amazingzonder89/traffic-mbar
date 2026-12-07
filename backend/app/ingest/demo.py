"""Synthetic demo data for sources without API keys.

Everything written here carries a `demo_*` source id, so the API and UI label it «демо».
Shapes are plausible (seasonality, Tết, COVID collapse and recovery), the levels are NOT real statistics.
"""
from __future__ import annotations

import math
import zlib
from datetime import date, datetime, timedelta

import numpy as np

from .reference import TET

# Annual 2019 baselines, millions (international, domestic) — demo only.
BASE = {
    "SGN": (8.6, 30.0), "HAN": (7.0, 22.0), "DAD": (3.5, 5.2), "CXR": (3.6, 3.4), "PQC": (0.6, 4.4),
    "HUI": (2.0, 2.8), "DLI": (0.3, 6.2), "HPH": (0.9, 8.6), "VDO": (5.0, 9.0), "UIH": (0.3, 4.6),
}
# Month weights (Jan..Dec), international / domestic.
SEASON_INT = {
    "SGN": [1.15, 1.1, 1.1, 1.0, .9, .85, .9, .95, .9, .95, 1.05, 1.25],
    "HAN": [1.1, 1.05, 1.15, 1.05, .9, .8, .85, .85, .9, 1.1, 1.15, 1.1],
    "DAD": [.95, 1.15, 1.2, 1.15, 1.1, 1.15, 1.15, 1.1, .85, .7, .7, .8],
    "CXR": [1.35, 1.4, 1.35, 1.15, .95, .85, .9, .9, .75, .7, .7, 1.0],
    "PQC": [1.5, 1.55, 1.4, 1.15, .7, .55, .6, .6, .55, .65, 1.1, 1.6],
    "default": [1.1, 1.1, 1.1, 1.0, .95, .9, .95, .95, .85, .9, 1.0, 1.1],
}
SEASON_DOM = {
    "SGN": [.95, .85, 1.0, 1.05, 1.0, 1.05, 1.1, 1.05, .95, .95, 1.0, 1.05],
    "HAN": [1.0, .9, 1.05, 1.1, 1.05, 1.0, .95, .95, .95, 1.0, 1.0, 1.05],
    "DAD": [.7, .85, .85, 1.05, 1.2, 1.45, 1.5, 1.25, .85, .65, .65, .7],
    "CXR": [.8, .95, .85, 1.0, 1.15, 1.45, 1.45, 1.2, .85, .7, .7, .85],
    "PQC": [1.15, 1.2, 1.0, 1.1, 1.05, 1.05, 1.1, .95, .75, .75, .85, 1.1],
    "DLI": [1.2, 1.3, .9, 1.0, .95, 1.0, 1.05, .95, .8, .8, .85, 1.25],
    "default": [.95, 1.0, .95, 1.05, 1.05, 1.15, 1.2, 1.05, .85, .85, .85, .95],
}
RESORT = {"DAD", "CXR", "PQC", "DLI", "VDO", "UIH", "HUI"}

# Recovery factor vs 2019 baseline, piecewise-linear between anchor dates (international, domestic).
RECOVERY = [
    ("2019-01-01", 0.94, 0.96), ("2019-12-31", 1.0, 1.0), ("2020-01-31", 1.0, 1.0), ("2020-02-29", 0.55, 0.6),
    ("2020-03-31", 0.12, 0.3), ("2020-04-15", 0.01, 0.05), ("2020-06-15", 0.01, 0.65), ("2020-07-25", 0.01, 0.75),
    ("2020-08-10", 0.01, 0.3), ("2020-10-01", 0.01, 0.6), ("2021-01-31", 0.01, 0.6), ("2021-02-15", 0.01, 0.35),
    ("2021-04-15", 0.01, 0.7), ("2021-05-15", 0.01, 0.35), ("2021-07-15", 0.005, 0.04), ("2021-10-15", 0.005, 0.15),
    ("2021-12-31", 0.01, 0.55), ("2022-03-14", 0.02, 0.8), ("2022-04-15", 0.06, 1.0), ("2022-07-01", 0.15, 1.1),
    ("2022-12-31", 0.3, 1.02), ("2023-03-31", 0.55, 1.03), ("2023-12-31", 0.75, 1.06), ("2024-06-30", 0.92, 1.08),
    ("2024-12-31", 1.0, 1.1), ("2025-12-31", 1.18, 1.14), ("2026-12-31", 1.3, 1.18), ("2028-12-31", 1.45, 1.25),
]
_REC_T = np.array([date.fromisoformat(a).toordinal() for a, _, _ in RECOVERY])
_REC_I = np.array([i for _, i, _ in RECOVERY])
_REC_D = np.array([d for _, _, d in RECOVERY])

# City-specific shocks (DAD Aug 2020 outbreak handled by DOM curve; extra per-city multipliers here).
CITY_INT_TILT = {"CXR": 1.08, "PQC": 1.12, "DAD": 1.05}  # faster international recovery after 2023

ORIGIN_MIX = {
    "SGN": {"VN": .62, "KR": .07, "CN": .06, "TW": .04, "SG": .04, "TH": .04, "MY": .03, "US": .03, "JP": .03, "AU": .02, "QA": .02},
    "HAN": {"VN": .6, "KR": .1, "CN": .08, "JP": .04, "TW": .03, "TH": .04, "SG": .03, "FR": .02, "QA": .03, "AE": .03},
    "DAD": {"VN": .55, "KR": .22, "CN": .06, "TW": .04, "JP": .03, "IN": .03, "SG": .03, "TH": .02, "HK": .02},
    "CXR": {"VN": .45, "KR": .17, "CN": .14, "RU": .11, "KZ": .05, "TW": .03, "IN": .02, "TH": .03},
    "PQC": {"VN": .62, "KR": .12, "CN": .05, "TW": .05, "SG": .04, "TH": .04, "IN": .04, "KZ": .02, "HK": .02},
}


def recovery(d: date) -> tuple[float, float]:
    t = d.toordinal()
    return float(np.interp(t, _REC_T, _REC_I)), float(np.interp(t, _REC_T, _REC_D))


def tet_effect(d: date, iata: str) -> tuple[float, float]:
    """Multipliers (int, dom) around Tết: big cities empty out, resorts fill up."""
    tet = date.fromisoformat(TET.get(d.year, TET[2026]))
    k = (d - tet).days
    if not -10 <= k <= 10:
        return 1.0, 1.0
    if iata in ("SGN", "HAN", "HPH"):
        return 1.0 - 0.15 * math.exp(-abs(k) / 4), 1.0 - 0.35 * math.exp(-((k - 2) ** 2) / 12)
    return 1.0 + 0.1 * math.exp(-abs(k) / 4), 1.0 + 0.55 * math.exp(-((k - 3) ** 2) / 8)


def long_weekend(d: date, iata: str) -> float:
    if iata not in RESORT:
        return 1.0
    if (d.month, d.day) in ((4, 29), (4, 30), (5, 1), (5, 2), (5, 3), (9, 1), (9, 2), (9, 3)):
        return 1.6
    return 1.0


def daily_visitors(iata: str, start: date, end: date, seed: int = 7):
    """Daily (international, domestic) arrivals for a city — the hidden 'truth' behind demo stats and flights."""
    rng = np.random.default_rng(zlib.crc32(f'{iata}:{seed}'.encode()))
    bi, bd = BASE[iata]
    si = SEASON_INT.get(iata, SEASON_INT["default"])
    sd = SEASON_DOM.get(iata, SEASON_DOM["default"])
    tilt = CITY_INT_TILT.get(iata, 1.0)
    out = []
    d = start
    noise_i = noise_d = 0.0
    while d <= end:
        ri, rd = recovery(d)
        if d.year >= 2023:
            ri *= 1 + (tilt - 1) * min(1, (d - date(2023, 1, 1)).days / 700)
        if iata == "DAD" and date(2020, 7, 25) <= d <= date(2020, 9, 15):
            rd *= 0.15
        if iata == "SGN" and date(2021, 6, 1) <= d <= date(2021, 10, 1):
            rd *= 0.4
        ti, td = tet_effect(d, iata)
        wk = 1.12 if d.weekday() >= 4 else 0.94
        noise_i = 0.7 * noise_i + rng.normal(0, 0.035)
        noise_d = 0.7 * noise_d + rng.normal(0, 0.04)
        vi = bi * 1e6 / 365 * si[d.month - 1] * ri * ti * math.exp(noise_i)
        vd = bd * 1e6 / 365 * sd[d.month - 1] * rd * td * wk * long_weekend(d, iata) * math.exp(noise_d)
        out.append((d, max(vi, 0.0), max(vd, 0.0)))
        d += timedelta(days=1)
    return out


def monthly_from_daily(rows):
    agg: dict[date, list[float]] = {}
    for d, vi, vd in rows:
        k = date(d.year, d.month, 1)
        a = agg.setdefault(k, [0.0, 0.0])
        a[0] += vi
        a[1] += vd
    return agg


def daily_flights(iata: str, rows, rng_seed: int = 11):
    """Daily arrivals by origin country, derived from visitors (air share ~55%, ~165 pax/flight)."""
    rng = np.random.default_rng(zlib.crc32(f'{iata}:f{rng_seed}'.encode()))
    mix = ORIGIN_MIX[iata]
    intl_mix = {k: v for k, v in mix.items() if k != "VN"}
    s = sum(intl_mix.values())
    for d, vi, vd in rows:
        dom_flights = vd * 0.42 / 165
        int_flights = vi * 0.85 / 175
        yield d, "VN", max(0, int(round(dom_flights * math.exp(rng.normal(0, 0.05)))))
        for cc, w in intl_mix.items():
            lam = int_flights * w / s
            yield d, cc, int(rng.poisson(max(lam, 0.01)))


COUNTRY_INT_2019 = 18.0  # millions, demo baseline for the whole country


def country_monthly(start: date, end: date):
    """Demo monthly international arrivals for Vietnam."""
    rng = np.random.default_rng(99)
    season = [1.12, 1.08, 1.05, 1.0, .92, .85, .9, .92, .85, .9, 1.05, 1.18]
    out = {}
    d = date(start.year, start.month, 1)
    while d <= end:
        mid = d + timedelta(days=14)
        ri, _ = recovery(mid)
        out[d] = COUNTRY_INT_2019 * 1e6 / 12 * season[d.month - 1] * ri * math.exp(rng.normal(0, 0.025))
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


DEMO_NEWS = [
    # iata, days_ago, type, impact, title_ru, title_en, summary_ru, summary_en
    ("CXR", 3, "flights", 0.6, "Новые рейсы из Алматы и Новосибирска", "New flights from Almaty and Novosibirsk",
     "Перевозчик объявил дополнительные еженедельные рейсы в Камрань на зимний сезон.",
     "A carrier announced extra weekly flights to Cam Ranh for the winter season."),
    ("CXR", 9, "weather", -0.4, "Сезон дождей: штормовое предупреждение", "Rainy season: storm warning",
     "Синоптики предупредили о сильных дождях на побережье Кханьхоа в ближайшие дни.",
     "Forecasters warned of heavy rain on the Khanh Hoa coast in the coming days."),
    ("CXR", 18, "festival", 0.3, "Городской фестиваль на набережной", "City festival on the waterfront",
     "Нячанг готовит программу событий на набережной Чан Фу к новогодним праздникам.",
     "Nha Trang is preparing a waterfront programme on Tran Phu for the New Year holidays."),
    ("PQC", 4, "visa", 0.7, "Безвизовый режим 30 дней для Фукуока сохраняется", "Phu Quoc 30-day visa exemption continues",
     "Власти подтвердили безвизовый въезд на остров для иностранцев на срок до 30 дней.",
     "Authorities confirmed visa-free entry to the island for foreigners for up to 30 days."),
    ("PQC", 12, "flights", 0.5, "Прямые рейсы из Сеула увеличены", "More direct flights from Seoul",
     "Авиакомпании добавили частоты на направлении Сеул — Фукуок в пиковый сезон.",
     "Airlines added frequencies on the Seoul–Phu Quoc route for the peak season."),
    ("DAD", 6, "weather", -0.6, "Тайфун у побережья центрального Вьетнама", "Typhoon off central Vietnam",
     "Часть рейсов в Дананг перенесена из-за тайфуна, туристам советуют следить за прогнозом.",
     "Some Da Nang flights were rescheduled due to the typhoon; tourists are advised to follow the forecast."),
    ("DAD", 15, "flights", 0.4, "Новый маршрут из Индии", "New route from India",
     "Открыт регулярный рейс из Мумбаи в Дананг.", "A scheduled route from Mumbai to Da Nang has opened."),
    ("HAN", 5, "festival", 0.3, "Осенний фестиваль в старом квартале", "Autumn festival in the Old Quarter",
     "Ханой проводит серию культурных событий в историческом центре.",
     "Hanoi is hosting a series of cultural events in the historic centre."),
    ("HAN", 20, "macro", 0.2, "Рост международных прибытий во Вьетнам", "International arrivals to Vietnam keep rising",
     "Статистика показывает продолжение восстановления въездного туризма.",
     "Statistics show continued recovery in inbound tourism."),
    ("SGN", 7, "flights", 0.3, "Расширение терминала T3 Таншоннят", "Tan Son Nhat T3 terminal expansion",
     "Новый терминал разгружает внутренние рейсы аэропорта.", "The new terminal relieves the airport's domestic traffic."),
    ("SGN", 25, "macro", -0.2, "Слабый спрос из Китая", "Soft demand from China",
     "Туроператоры отмечают более медленное восстановление китайского рынка.",
     "Tour operators note a slower recovery of the Chinese market."),
    (None, 2, "visa", 0.5, "Расширение списка безвизовых стран", "Visa-free list expanded",
     "Правительство расширило список стран с безвизовым въездом на 45 дней.",
     "The government expanded the list of countries with 45-day visa-free entry."),
]


def now_utc() -> datetime:
    return datetime.utcnow()


# ── Demo signal layer ──────────────────────────────────
# A hidden "truth": each market's arrivals respond to home weather, the FX rate, news tone and
# calendar; search interest leads arrivals by ~6 weeks. The model must rediscover this from the
# generated series — which is how we check the pipeline end to end without live keys.
MARKET_BASE_2019 = {"CN": 5.8e6, "KR": 4.3e6, "RU": 0.65e6, "KZ": 0.05e6, "JP": 0.95e6, "TW": 0.93e6}  # demo, per year
MARKET_SEASON = {
    "RU": [1.5, 1.45, 1.3, 1.0, .75, .65, .7, .75, .7, .9, 1.15, 1.45],
    "KZ": [1.35, 1.3, 1.25, 1.0, .8, .75, .8, .85, .75, .9, 1.05, 1.4],
    "KR": [1.25, 1.1, .95, .95, .9, .95, 1.1, 1.15, .9, .95, .9, 1.0],
    "CN": [1.1, 1.25, .95, .9, .85, .9, 1.05, 1.1, .85, 1.05, .9, .95],
    "JP": [.95, .9, 1.25, .95, .85, .8, .9, 1.25, 1.05, .95, .95, 1.1],
    "TW": [1.15, 1.2, .9, .95, .9, .95, 1.05, 1.0, .9, .95, .95, 1.05],
}
# market-specific post-2023 path (demo; directions follow 2026 reporting: RU strong growth, KR softening late 2026)
MARKET_PATH = {
    "RU": [("2023-01-01", .45), ("2024-12-31", .9), ("2025-12-31", 1.6), ("2026-12-31", 3.6), ("2027-12-31", 4.6)],
    "KR": [("2023-01-01", .55), ("2024-12-31", 1.05), ("2025-12-31", 1.08), ("2026-06-30", 1.02), ("2026-12-31", .9), ("2027-12-31", .86)],
    "CN": [("2023-01-01", .1), ("2023-12-31", .3), ("2024-12-31", .65), ("2025-12-31", .85), ("2026-12-31", .86), ("2027-12-31", .9)],
    "KZ": [("2023-01-01", .8), ("2024-12-31", 3.0), ("2025-12-31", 5.0), ("2026-12-31", 7.0), ("2027-12-31", 8.5)],
    "JP": [("2023-01-01", .35), ("2024-12-31", .75), ("2025-12-31", .85), ("2026-12-31", .8), ("2027-12-31", .82)],
    "TW": [("2023-01-01", .45), ("2024-12-31", .95), ("2025-12-31", 1.15), ("2026-12-31", 1.25), ("2027-12-31", 1.32)],
}
TRUE_BETA = {"temp": -0.012, "fx": 0.45, "tone": 0.04, "holiday": 0.35}


def _path(m: str, d: date) -> float:
    pts = MARKET_PATH[m]
    if d < date.fromisoformat(pts[0][0]):
        ri, _ = recovery(d)
        return ri
    t = [date.fromisoformat(a).toordinal() for a, _ in pts]
    return float(np.interp(d.toordinal(), t, [v for _, v in pts]))


def demo_signals(start: date, end: date, seed: int = 5):
    """Yields (key, day, value, is_forecast) for weather, FX, tone; returns market daily truth + search."""
    from .markets import MARKETS, ORIGIN_HOLIDAYS, SEARCH_TERMS
    rng = np.random.default_rng(seed)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    fc_end = end + timedelta(days=16)
    fc_days = [end + timedelta(days=i) for i in range(1, 17)]
    # the hidden truth runs 60 days past today so that search (which leads arrivals) is consistent at the edge;
    # those future days are never written as arrivals
    ext_days = [end + timedelta(days=i) for i in range(17, 61)]
    out_rows: list[tuple[str, date, float, bool]] = []
    truth: dict[str, dict[date, float]] = {}
    for m in MARKETS:
        # weather anomaly: AR(1), °C
        a, temp = 0.0, {}
        for d in days + fc_days + ext_days:
            a = 0.93 * a + rng.normal(0, 1.1)
            temp[d] = a
        # FX: VND per unit, random walk with regime drift (RUB weak 2022, firm 2025–26)
        base_fx = {"RU": 300, "KR": 18, "CN": 3400, "KZ": 52, "JP": 170, "TW": 760}[m]
        lf, fx = 0.0, {}
        all_days = days + fc_days + ext_days
        for d in all_days:
            drift = {"RU": (-0.0012 if d.year == 2022 else 0.0004 if d.year >= 2025 else 0.0)}.get(m, -0.00005 if m in ("KR", "JP") and d.year == 2026 else 0.0)
            lf += drift + rng.normal(0, 0.006)
            fx[d] = base_fx * np.exp(lf)
        # news tone about Vietnam in home media; shocks
        tone, t0 = {}, 0.0
        for d in all_days:
            t0 = 0.9 * t0 + rng.normal(0, 0.25)
            tone[d] = 0.6 + t0 + (-1.6 if m == "KR" and date(2026, 9, 1) <= d <= date(2026, 11, 20) else 0.0)
        hol = {d for y in range(start.year, fc_end.year + 2) for a_, b_ in ORIGIN_HOLIDAYS[m](y)
               for d in (a_ + timedelta(days=i) for i in range((b_ - a_).days + 1))}
        # truth: daily arrivals
        yr = MARKET_BASE_2019[m] / 365
        tr = {}
        fxs = np.array([fx[d] for d in all_days])
        for i, d in enumerate(all_days):
            fx_yoy = np.log(fxs[i] / fxs[i - 365]) if i >= 365 else 0.0
            tmean = np.mean([temp[all_days[j]] for j in range(max(0, i - 21), i + 1)])
            tn = np.mean([tone[all_days[j]] for j in range(max(0, i - 45), i)]) - 0.6 if i else 0.0
            eff = TRUE_BETA["temp"] * tmean + TRUE_BETA["fx"] * fx_yoy + TRUE_BETA["tone"] * tn + TRUE_BETA["holiday"] * (d in hol)
            tr[d] = yr * MARKET_SEASON[m][d.month - 1] * _path(m, d) * np.exp(eff + rng.normal(0, 0.05))
        truth[m] = tr
        out_rows += [(f"wx:{m}:temp_anom", d, temp[d], False) for d in days]
        out_rows += [(f"wx:{m}:temp_anom", d, temp[d] + rng.normal(0, 0.5), True) for d in fc_days]
        out_rows += [(f"fx:{m}", d, fx[d], False) for d in days]
        out_rows += [(f"news:{m}:tone", d, tone[d], False) for d in days if d >= end - timedelta(days=400)]
        # search: weekly index that leads arrivals by ~6 weeks
        if MARKETS[m]["search"]:
            for iata in SEARCH_TERMS[MARKETS[m]["search"]]:
                w = start + timedelta(days=(6 - start.weekday()) % 7)
                while w <= end - timedelta(days=7):
                    lead = [tr.get(w + timedelta(days=42 + k)) for k in range(7)]
                    lead = [x for x in lead if x]
                    v = np.mean(lead) * (1.0 if iata in ("VN", "CXR") else 0.6) * np.exp(rng.normal(0, 0.06))
                    out_rows.append((f"search:{m}:{iata}", w, float(v) / 100, False))
                    w += timedelta(days=7)
    return out_rows, truth
