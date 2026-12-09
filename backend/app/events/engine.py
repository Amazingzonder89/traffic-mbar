"""What is happening in a city in the next months, how much it matters and how many extra people it may bring.

For every event in the window we compute:
* significance 0–100 — scale of the event (local → international), its length, known attendance; for a holiday in a
  guests' home country — how big that country is in the city's international flow;
* inflow — extra arrivals over the event days = baseline arrivals per day × uplift × days, with a range of ±50 %
  (the uplift is a prior by scale, not a measurement: it is shown as an estimate, never added to the forecast);
* in_forecast — the forecast model already includes Vietnamese public holidays and home-country holidays, so those
  are shown for context and their inflow is marked «already in the forecast».

Sources: the curated calendar in `catalog.py` (dates checked, url kept) + festival news found by the RSS classifier,
with the event date read from the article text when it is there.
"""
from __future__ import annotations

import math
import re
from datetime import date, timedelta

from ..i18n import L, LANGS, compact
from . import lunar
from .catalog import ALL, EVENTS, MARKET_HOLIDAYS

WINDOW_DAYS = 120
SCALE_BASE = {"local": 25, "regional": 45, "national": 62, "international": 80}
UPLIFT = {"local": 0.02, "regional": 0.05, "national": 0.08, "international": 0.15}
KIND_UPLIFT = {"countdown": 1.2, "sport": 0.8, "culture": 0.6, "holiday": 1.0, "festival": 1.0}
RESORT_TET = 0.12  # domestic travel into resorts over Tết (days 2–5)
MARKET_HOLIDAY_LIFT = 0.30  # a home holiday lifts that market's arrivals by ~30 % on those days (prior of the signal model)

LEVELS = [(75, "very_high"), (55, "high"), (35, "medium"), (0, "low")]
MONTHS = {
    "ru": ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


def when_text(a: date, b: date) -> dict[str, str]:
    """«19–31 дек» / «19–31 Dec» / «19–31/12»; across months «30 дек – 3 янв»."""
    out = {}
    for lang in LANGS:
        if lang == "vi":
            out[lang] = f"{a.day}/{a.month}" if a == b else (f"{a.day}–{b.day}/{b.month}" if a.month == b.month
                                                             else f"{a.day}/{a.month} – {b.day}/{b.month}")
            continue
        m = MONTHS[lang]
        if a == b:
            out[lang] = f"{a.day} {m[a.month - 1]}" if lang == "ru" else f"{a.day} {m[a.month - 1]}"
        elif a.month == b.month:
            out[lang] = f"{a.day}–{b.day} {m[b.month - 1]}"
        else:
            out[lang] = f"{a.day} {m[a.month - 1]} – {b.day} {m[b.month - 1]}"
    return out


def _expand(ev: dict, start: date, end: date) -> list[tuple[date, date, str, str | None]]:
    """All editions of an event that overlap [start, end]: (first day, last day, confidence, url)."""
    w = ev["when"]
    out = []
    if w[0] == "dates":
        return [(a, b, c, u) for a, b, c, u in w[1] if b >= start and a <= end]
    if w[0] == "solar":
        _, m, d, days = w
        for y in (start.year - 1, start.year, start.year + 1):
            a = date(y, m, d)
            out.append((a, a + timedelta(days=days - 1), ev.get("confidence", "confirmed"), None))
    elif w[0] == "lunar":
        _, lm, ld, days, shift = w
        for ly in (start.year - 1, start.year, start.year + 1):
            a = lunar.to_solar(ld, lm, ly)
            if a:
                a += timedelta(days=shift)
                out.append((a, a + timedelta(days=days - 1), ev.get("confidence", "confirmed"), None))
    elif w[0] == "lunar_monthly":
        _, ld, days = w
        d = start
        seen = set()
        while d <= end:
            dd, lm, ly, leap = lunar.to_lunar(d)
            if dd == ld and (lm, ly, leap) not in seen:
                seen.add((lm, ly, leap))
                out.append((d, d + timedelta(days=days - 1), ev.get("confidence", "confirmed"), None))
            d += timedelta(days=1)
    return [x for x in out if x[1] >= start and x[0] <= end]


def _level(score: float) -> str:
    return next(name for t, name in LEVELS if score >= t)


class Baseline:
    """Expected arrivals per day for any date: the forecast where we have one, else the same month last year."""

    def __init__(self, payload: dict):
        self.days: dict[date, float] = {}
        for hz in ("90", "30", "7"):
            ch = ((payload.get("horizons") or {}).get(hz) or {}).get("chart") or {}
            step = 7 if ch.get("granularity") == "week" else 1
            for p in ch.get("points", []):
                if p.get("forecast") is None:
                    continue
                d0 = date.fromisoformat(p["t"])
                for i in range(step):
                    self.days[d0 + timedelta(days=i)] = float(p["forecast"])  # finer horizons overwrite coarser ones
        self.month: dict[int, float] = {}
        for row in ((payload.get("history") or {}).get("monthly") or [])[-12:]:
            y, m = int(row["period"][:4]), int(row["period"][5:7])
            dim = (date(y + (m == 12), m % 12 + 1, 1) - date(y, m, 1)).days
            self.month[m] = row["total"] / dim
        self.intl_share = 0.0
        mon = ((payload.get("history") or {}).get("monthly") or [])[-12:]
        if mon:
            self.intl_share = sum(r["international"] for r in mon) / max(sum(r["total"] for r in mon), 1)

    def per_day(self, d: date) -> float | None:
        return self.days.get(d) or self.month.get(d.month)

    def total(self, a: date, b: date) -> float | None:
        vals = [self.per_day(a + timedelta(days=i)) for i in range((b - a).days + 1)]
        vals = [v for v in vals if v]
        return sum(vals) if vals else None


def _inflow(base: Baseline, a: date, b: date, uplift: float) -> dict | None:
    tot = base.total(a, b)
    if not tot or not uplift:
        return None
    extra = tot * uplift
    return {"pct": round(uplift * 100, 1), "extra": round(extra), "lo": round(extra * 0.5), "hi": round(extra * 1.5),
            "per_day": round(extra / ((b - a).days + 1))}


def _horizons(a: date, b: date, today: date) -> list[str]:
    return [h for h in ("7", "30", "90") if a <= today + timedelta(days=int(h) - 1) and b >= today]


DATE_RE = re.compile(r"(?<!\d)(\d{1,2})\s*(?:[-–]\s*(\d{1,2}))?\s*/\s*(\d{1,2})(?:\s*/\s*(20\d\d))?(?!\d)")


def dates_in_text(text: str, published: date) -> tuple[date, date] | None:
    """First date range written in a Vietnamese/Russian article («ngày 20/12», «19 - 31/12», «30/12/2026»)
    that is in the future of the publication; None if the text gives no date."""
    found = []
    for m in DATE_RE.finditer(text):
        d1, d2, mo, y = int(m.group(1)), m.group(2), int(m.group(3)), m.group(4)
        if not (1 <= mo <= 12 and 1 <= d1 <= 31):
            continue
        year = int(y) if y else published.year + (1 if mo < published.month - 1 else 0)
        try:
            a = date(year, mo, d1)
            b = date(year, mo, int(d2)) if d2 else a
        except ValueError:
            continue
        if b < a:
            b = a
        if published - timedelta(days=2) <= a <= published + timedelta(days=150):
            found.append((a, b))
    if not found:
        return None
    a, b = found[0]
    if b == a and len(found) > 1 and a < found[1][0] <= a + timedelta(days=40):
        b = found[1][1]  # «từ ngày 30/12 đến 3/1»
    return a, b


def city_events(iata: str, today: date, payload: dict, markets: list[dict] | None, news: list[dict]) -> dict:
    """The «События и наплыв» block for one city."""
    start, end = today, today + timedelta(days=WINDOW_DAYS)
    base = Baseline(payload)
    items: list[dict] = []
    resort = iata in {"CXR", "PQC", "DAD", "VDO", "UIH", "DLI", "HUI"}
    for ev in EVENTS:
        if ev["cities"] != ALL and iata not in ev["cities"]:
            continue
        for a, b, conf, url in _expand(ev, start - timedelta(days=10), end):
            if b < today:
                continue
            scale, kind = ev["scale"], ev["kind"]
            score = SCALE_BASE[scale] + min(10, 2 * math.log10(max(ev.get("attendance", 1), 1)))
            score += 5 if (b - a).days >= 4 else 0
            eff = ev.get("effect")
            if isinstance(eff, dict):
                uplift = eff.get(iata, RESORT_TET if (ev["key"] == "tet" and resort) else 0.0)
            elif eff is not None:
                uplift = float(eff)
            else:
                uplift = UPLIFT[scale] * KIND_UPLIFT.get(kind, 1.0)
            if ev["key"] == "tet":
                score = 90
            item = {
                "id": f"{ev['key']}:{a.isoformat()}", "key": ev["key"], "kind": kind, "scale": scale, "market": None,
                "name": ev["name"], "about": ev["about"], "start": a.isoformat(), "end": b.isoformat(), "days": (b - a).days + 1,
                "when": when_text(a, b), "confidence": conf, "url": url, "source": "calendar",
                "in_forecast": bool(ev.get("in_forecast")), "significance": round(min(score, 100)),
                "inflow": _inflow(base, max(a, today), b, uplift), "horizons": _horizons(a, b, today),
            }
            item["level"] = _level(item["significance"])
            items.append(item)
    # holidays in the guests' home countries, weighted by how many guests come from there
    mix = {m["code"]: m["mix_pct"] / 100 for m in (markets or [])}
    names = {m["code"]: m["name"] for m in (markets or [])}
    for mh in MARKET_HOLIDAYS:
        share = base.intl_share * mix.get(mh["market"], 0.0)
        if share < 0.01:
            continue
        for a, b, conf, url in mh["dates"]:
            if b < today or a > end:
                continue
            score = 20 + 220 * share
            item = {
                "id": f"{mh['key']}:{a.isoformat()}", "key": mh["key"], "kind": "market_holiday", "scale": "international",
                "market": mh["market"], "market_name": names.get(mh["market"]), "name": mh["name"], "about": mh["about"],
                "start": a.isoformat(), "end": b.isoformat(), "days": (b - a).days + 1, "when": when_text(a, b),
                "confidence": conf, "url": url, "source": "calendar", "in_forecast": True,
                "significance": round(min(score, 95)), "share_pct": round(share * 100, 1),
                "inflow": _inflow(base, max(a, today), b, share * MARKET_HOLIDAY_LIFT), "horizons": _horizons(a, b, today),
            }
            item["level"] = _level(item["significance"])
            items.append(item)
    # festivals found in the news, if the article says when
    known = " ".join(f"{e['name']['vi']} {e['name']['en']}".lower() for e in items)
    for n in news:
        if n.get("type") != "festival" or n.get("demo"):
            continue
        title = n["title"]["en"]
        rng = dates_in_text(f"{title}. {n['summary']['en']}", date.fromisoformat(n["date"]))
        if not rng or rng[1] < today or rng[0] > end:
            continue
        words = [w for w in re.findall(r"\w{5,}", title.lower()) if w not in {"festival", "hội", "chương", "trình"}]
        if words and sum(w in known for w in words) >= max(2, len(words) // 2):
            continue  # already in the calendar
        a, b = rng
        score = 30 + 40 * min(abs(n.get("impact") or 0), 1)
        item = {
            "id": f"news:{n['id']}", "key": f"news:{n['id']}", "kind": "festival", "scale": "regional", "market": None,
            "name": {l: title for l in LANGS},
            "about": L(f"Из новостей ({n['source']}). Дата взята из текста статьи.", f"From the news ({n['source']}). The date is taken from the article.",
                       f"Từ tin tức ({n['source']}). Ngày lấy từ nội dung bài viết."),
            "start": a.isoformat(), "end": b.isoformat(), "days": (b - a).days + 1, "when": when_text(a, b),
            "confidence": "news", "url": n.get("url"), "source": "news", "in_forecast": False,
            "significance": round(score), "inflow": _inflow(base, max(a, today), b, UPLIFT["regional"] * 0.7),
            "horizons": _horizons(a, b, today),
        }
        item["level"] = _level(item["significance"])
        items.append(item)
    items.sort(key=lambda x: (x["start"], -x["significance"]))
    by_h = {}
    for h in ("7", "30", "90"):
        sel = [x for x in items if h in x["horizons"]]
        extra = sum((x["inflow"] or {}).get("extra", 0) for x in sel if not x["in_forecast"] and x["inflow"])
        top = max(sel, key=lambda x: (x["significance"], -abs((x["inflow"] or {}).get("extra", 0))), default=None)
        by_h[h] = {"count": len(sel), "extra_outside_forecast": round(extra), "top": top["id"] if top else None,
                   "high": sum(1 for x in sel if x["level"] in ("high", "very_high"))}
    return {"window": {"start": start.isoformat(), "end": end.isoformat()}, "items": items, "by_horizon": by_h}


def big_event(block: dict, h: str) -> dict | None:
    """The most significant event inside horizon h, for the «что делать» list."""
    top = (block or {}).get("by_horizon", {}).get(h, {}).get("top")
    ev = next((x for x in (block or {}).get("items", []) if x["id"] == top), None)
    if not ev or ev["significance"] < 45 or ev["kind"] == "market_holiday":
        return None
    return ev


def short_extra(v: float, lang: str) -> str:
    return compact(v, lang)
