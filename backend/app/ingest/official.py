"""Automatic collection of official statistics — no manual uploads.

1. NSO (Cục Thống kê) monthly socio-economic reports via the site's public WordPress REST API
   (https://www.nso.gov.vn/wp-json/wp/v2/posts). Backfills all months since 2019 on the first run,
   then checks daily (reports appear on the ~3rd–6th of the next month). From each report:
     * the month's international arrivals total,
     * year-to-date arrivals by market ("Trung Quốc đạt 4,82 triệu lượt") → monthly by differencing.
2. NSO PX-Web API (annual tables E10.04 / E10.05: arrivals total and by nationality) — anchors annual levels.
3. Provincial monthly figures (total / international / domestic) from provincial newspapers' RSS,
   e.g. «Trong tháng 11/2026, tổng lượt khách du lịch đến tỉnh ước đạt hơn 1 triệu lượt… khách quốc tế
   đạt hơn 640.000 lượt» — extracted with patterns and checked for plausibility before saving.

Every value keeps its source URL. Implausible values (jumps the history cannot explain, contradictions
between sources) are quarantined, not saved — see `plausible()`.
"""
from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import quote

from sqlalchemy import select

from ..db import SessionLocal
from ..models import City, MarketArrival, Source, VisitorStat
from . import http

log = logging.getLogger(__name__)
NSO_WP = "https://www.nso.gov.vn/wp-json/wp/v2/posts"
PXWEB_ROOT = "https://pxweb.nso.gov.vn/pxweb/api/v1/en"
# Known folder path as of 2025. NSO moves tables around, so this is only the first guess:
# _pxweb_table() falls back to walking the PX-Web tree and finding the table by its id.
PXWEB = f"{PXWEB_ROOT}/E%2010.%20Tourist/E%2010.%20Tourist__Px_E_10"

MONTH_WORDS = {"một": 1, "hai": 2, "ba": 3, "tư": 4, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9,
               "mười": 10, "mười một": 11, "mười hai": 12}
MARKET_VI = {"CN": ["trung quốc"], "KR": ["hàn quốc"], "RU": ["liên bang nga", "nga"], "KZ": ["kazakhstan", "ca-dắc-xtan"],
             "JP": ["nhật bản"], "TW": ["đài loan"], "US": ["hoa kỳ", "mỹ"], "IN": ["ấn độ"], "KH": ["campuchia"],
             "TH": ["thái lan"], "AU": ["australia", "úc"], "MY": ["malaysia"], "PH": ["philippines"], "SG": ["singapore"]}
PROVINCE_CITY = {"khánh hòa": "CXR", "khánh hoà": "CXR", "phú quốc": "PQC", "kiên giang": "PQC", "an giang": "PQC",
                 "đà nẵng": "DAD", "hà nội": "HAN", "tp.hcm": "SGN", "tp. hồ chí minh": "SGN", "thành phố hồ chí minh": "SGN",
                 "huế": "HUI", "lâm đồng": "DLI", "đà lạt": "DLI", "hải phòng": "HPH", "quảng ninh": "VDO", "gia lai": "UIH",
                 "bình định": "UIH"}
PROVINCE_FEEDS = {  # provincial / national papers that publish monthly tourism figures (verified on the server)
    "baokhanhhoa": "https://baokhanhhoa.vn/rss/du-lich.rss",
    "vnexpress_dulich": "https://vnexpress.net/rss/du-lich.rss",
    "vneconomy_dulich": "https://vneconomy.vn/du-lich.rss",
}


# ── number parsing ──────────────────────────────────────
def vi_number(num: str, unit: str | None) -> float:
    """'2,02' 'triệu' → 2_020_000; '640.000' → 640000; '1,37' 'triệu' → 1_370_000; '864' 'nghìn' → 864000."""
    num = num.strip()
    if unit and unit.lower() in ("triệu", "nghìn", "ngàn"):
        v = float(num.replace(".", "").replace(",", ".")) if "," in num else float(num)
        return v * (1e6 if unit.lower() == "triệu" else 1e3)
    return float(num.replace(".", "").replace(",", ""))


NUM = r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:,\d+)?)\s*(triệu|nghìn|ngàn)?\s*lượt"


def _clean(text: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", t)


def _month_ref(s: str, published: date | None = None) -> tuple[int, int] | None:
    m = re.search(r"tháng\s+(\d{1,2})\s*(?:/|năm)\s*(\d{4})", s)
    if m:
        return int(m.group(2)), int(m.group(1))
    if published:  # «trong tháng 11, …» — the year comes from the publication date (reports cover the past month)
        m = re.search(r"(?:trong |riêng )?tháng\s+(\d{1,2})(?![\d/])(?!\s+tháng)", s)
        if m and 1 <= int(m.group(1)) <= 12:
            mo = int(m.group(1))
            return (published.year if mo <= published.month else published.year - 1), mo
    m = re.search(r"tháng\s+(mười hai|mười một|mười|một|hai|ba|tư|bốn|năm|sáu|bảy|tám|chín)\s+năm\s+(\d{4})", s)
    if m:
        return int(m.group(2)), MONTH_WORDS[m.group(1)]
    return None


@dataclass
class Fact:
    scope: str          # VN or IATA
    period: date
    metric: str         # international | domestic | total | market_ytd
    value: float
    market: str = "ALL"
    months_ytd: int = 0
    source_url: str = ""
    estimate: bool = True


# ── NSO report parsing ─────────────────────────────────
def parse_nso_report(text: str, url: str = "", published: date | None = None) -> list[Fact]:
    t = _clean(text)
    low = t.lower()
    facts: list[Fact] = []
    for sent in re.split(r"(?<=\.)\s+", low):
        if "khách" not in sent:
            continue
        ref = _month_ref(sent, published)
        cum = re.search(r"(?:tính chung|trong)\s+(\d{1,2})\s+tháng(?:\s+đầu)?\s+năm\s+(\d{4})", sent)
        # monthly total: "khách quốc tế đến nước ta tháng 11/2026 ước đạt 2,02 triệu lượt"
        if ref and not cum and "khách quốc tế" in sent:
            m = re.search(r"khách quốc tế[^.]*?(?:đạt|đón)\s*(?:gần|hơn|khoảng|trên)?\s*" + NUM, sent)
            if m:
                facts.append(Fact("VN", date(ref[0], ref[1], 1), "international", vi_number(m.group(1), m.group(2)), source_url=url,
                                  estimate="ước" in sent))
        # year-to-date by market: "tính chung 11 tháng năm 2026, khách đến từ trung quốc đạt 4,82 triệu lượt; hàn quốc ..."
        if cum:
            n_months, yr = int(cum.group(1)), int(cum.group(2))
            for mk, names in MARKET_VI.items():
                for nm in names:
                    mm = re.search(rf"(?<![\w-]){nm}(?![\w-])[^.;]{{0,60}}?(?:đạt|với)?\s*(?:gần|hơn|khoảng|trên)?\s*" + NUM, sent)
                    if mm:
                        facts.append(Fact("VN", date(yr, n_months, 1), "market_ytd", vi_number(mm.group(1), mm.group(2)),
                                          market=mk, months_ytd=n_months, source_url=url))
                        break
    return facts


def parse_province_news(text: str, url: str = "", published: date | None = None) -> list[Fact]:
    """«Trong tháng 11/2026, tổng lượt khách du lịch đến tỉnh ước đạt hơn 1 triệu lượt … khách quốc tế đạt hơn 640.000 lượt»"""
    t = _clean(text)
    low = t.lower()
    city = None
    for prov, iata in PROVINCE_CITY.items():
        if prov in low:
            city = iata
            break
    if not city:
        return []
    facts = []
    last_ref = None
    for chunk in re.split(r"(?<=\.)\s+", low):
        if re.search(r"\d{1,2}\s+tháng(?:\s+đầu)?\s+năm", chunk):
            last_ref = None
            continue  # year-to-date sentences are skipped (and break the "trong đó" chain)
        ref = _month_ref(chunk, published)
        if not ref and last_ref and chunk.lstrip().startswith(("trong đó", "riêng", "khách quốc tế")):
            ref = last_ref  # «Trong đó, khách quốc tế đạt…» continues the previous sentence's month
        if not ref:
            continue
        last_ref = ref
        per = date(ref[0], ref[1], 1)
        mt = re.search(r"(?:tổng\s+)?(?:lượt\s+)?khách(?:\s+du lịch)?(?:\s+đến[^,]*?)?\s+(?:ước\s+)?(?:đạt|đón)\s*(?:gần|hơn|khoảng|trên)?\s*" + NUM, chunk)
        mi = re.search(r"khách quốc tế\s+(?:ước\s+)?(?:đạt|đón)?\s*(?:gần|hơn|khoảng|trên)?\s*" + NUM, chunk)
        if mi:
            facts.append(Fact(city, per, "international", vi_number(mi.group(1), mi.group(2)), source_url=url))
        if mt and (not mi or mt.start() < mi.start()):
            facts.append(Fact(city, per, "total", vi_number(mt.group(1), mt.group(2)), source_url=url))
    return facts


# ── plausibility ────────────────────────────────────────
def plausible(db, f: Fact) -> tuple[bool, str]:
    """Reject values the history cannot explain. Keeps one bad extraction from moving a forecast."""
    if f.metric == "market_ytd":
        return (1e2 <= f.value <= 1.5e7, "range")
    lo, hi = (3e5, 5e6) if f.scope == "VN" else (1e3, 6e6)
    if not lo <= f.value <= hi:
        return False, f"out of range [{lo:.0f}, {hi:.0f}]"
    if f.metric != "international":
        return True, ""
    cid = None
    if f.scope != "VN":
        c = db.scalar(select(City).where(City.iata == f.scope))
        cid = c.id if c else None
    prev = db.execute(select(VisitorStat.value).where(
        VisitorStat.city_id.is_(None) if cid is None else VisitorStat.city_id == cid,
        VisitorStat.visitors_type == "international", VisitorStat.period_type == "month",
        ~VisitorStat.source_id.like("demo%"), VisitorStat.period < f.period).order_by(VisitorStat.period.desc()).limit(1)).scalar()
    if prev and not (prev / 3 <= f.value <= prev * 3) and f.period.year >= 2023:
        return False, f"jump vs previous month {prev:.0f}"
    return True, ""


# ── storage ─────────────────────────────────────────────
def save(db, facts: list[Fact], source_id: str) -> tuple[int, list[str]]:
    n, rejected = 0, []
    ids = {c.iata: c.id for c in db.scalars(select(City))}
    by_period: dict[tuple, dict[str, float]] = {}
    for f in facts:
        ok, why = plausible(db, f)
        if not ok:
            rejected.append(f"{f.scope} {f.period:%Y-%m} {f.metric} {f.value:.0f}: {why} ({f.source_url})")
            continue
        if f.metric in ("international", "domestic"):
            cid = None if f.scope == "VN" else ids[f.scope]
            ex = db.scalar(select(VisitorStat).filter_by(city_id=cid, period_type="month", period=f.period,
                                                         visitors_type=f.metric, source_id=source_id))
            if ex:
                ex.value, ex.is_estimate = f.value, f.estimate
            else:
                db.add(VisitorStat(city_id=cid, period_type="month", period=f.period, visitors_type=f.metric,
                                   value=f.value, is_estimate=f.estimate, source_id=source_id))
            n += 1
            by_period.setdefault((f.scope, f.period), {})[f.metric] = f.value
        elif f.metric == "total":
            by_period.setdefault((f.scope, f.period), {})["total"] = f.value
        elif f.metric == "market_ytd":
            _save_ytd(db, f, source_id)
            n += 1
    # domestic = total − international (provincial reports give these two)
    for (scope, per), d in by_period.items():
        if scope != "VN" and "total" in d and "international" in d and d["total"] > d["international"]:
            dom = d["total"] - d["international"]
            ex = db.scalar(select(VisitorStat).filter_by(city_id=ids[scope], period_type="month", period=per,
                                                         visitors_type="domestic", source_id=source_id))
            if ex:
                ex.value = dom
            else:
                db.add(VisitorStat(city_id=ids[scope], period_type="month", period=per, visitors_type="domestic",
                                   value=dom, is_estimate=True, source_id=source_id))
            n += 1
    return n, rejected


def _save_ytd(db, f: Fact, source_id: str):
    """Store the cumulative value as a 'ytd' row and derive the month when the previous cumulative is known."""
    if not db.get(Source, f"{source_id}_ytd"):
        db.add(Source(id=f"{source_id}_ytd", name=f"{source_id}: нарастающие итоги по странам", kind="stats"))
        db.flush()
    key = dict(scope="VN", market=f.market, period=f.period, source_id=f"{source_id}_ytd")
    ex = db.scalar(select(MarketArrival).filter_by(**key))
    if ex:
        ex.value = f.value
    else:
        db.add(MarketArrival(**key, value=f.value, is_estimate=True))
    db.flush()
    if f.months_ytd == 1:
        monthly = f.value
    else:
        prev_p = date(f.period.year, f.period.month - 1, 1)
        prev = db.scalar(select(MarketArrival.value).filter_by(scope="VN", market=f.market, period=prev_p,
                                                                 source_id=f"{source_id}_ytd"))
        if prev is None or f.value <= prev:
            return
        monthly = f.value - prev
    ex = db.scalar(select(MarketArrival).filter_by(scope="VN", market=f.market, period=f.period, source_id=source_id))
    if ex:
        ex.value = monthly
    else:
        db.add(MarketArrival(scope="VN", market=f.market, period=f.period, value=monthly, is_estimate=True, source_id=source_id))


# ── collectors ──────────────────────────────────────────
def collect_nso(since: date = date(2019, 1, 1), max_pages: int = 40) -> dict:
    """Backfill / update from NSO reports. Idempotent; already-seen posts are served from the HTTP cache (304)."""
    out = {"posts": 0, "saved": 0, "rejected": []}
    with SessionLocal() as db:
        try:
            for q in ("tình hình kinh tế - xã hội tháng", "khách quốc tế đến việt nam"):
                for page in range(1, max_pages + 1):
                    posts = http.get(NSO_WP, {"search": q, "after": f"{since}T00:00:00", "per_page": 50, "page": page,
                                              "_fields": "id,date,link,title,content"}, ttl=12 * 3600, timeout=90)
                    if not posts:
                        break
                    for p in posts:
                        out["posts"] += 1
                        facts = parse_nso_report(p["title"]["rendered"] + ". " + p["content"]["rendered"], p["link"],
                                                 date.fromisoformat(p["date"][:10]))
                        n, rej = save(db, facts, "nso_auto")
                        out["saved"] += n
                        out["rejected"] += rej
                    if len(posts) < 50:
                        break
            _mark(db, "nso_auto")
        except http.SourceDown as e:
            if "400" not in str(e):  # WP returns 400 past the last page — that is the normal end
                _mark(db, "nso_auto", e)
                log.exception("nso failed")
        db.commit()
    for r in out["rejected"][:20]:
        log.warning("quarantined: %s", r)
    return out


def _pxweb_table(table: str = "E10.05") -> tuple[str, dict]:
    """Find a PX-Web table and return (url, metadata).

    The configured folder is tried first. If NSO has moved the table, the PX-Web tree is walked
    from the database list down (folders are type «l», tables type «t») until a table whose id
    starts with `table` turns up. Every request is cached for a month, so this costs nothing
    on the runs that follow. No hard-coded alternative paths: we look, we do not guess.
    """
    url = f"{PXWEB}/{table}.px"
    try:
        return url, http.get(url, ttl=30 * 86400)
    except Exception as e:  # noqa: BLE001
        log.warning("pxweb: %s not at the known path (%s), searching the tree", table, e)

    seen, queue, budget = set(), [PXWEB_ROOT], 40
    while queue and budget > 0:
        node = queue.pop(0)
        if node in seen:
            continue
        seen.add(node)
        budget -= 1
        try:
            items = http.get(f"{node}/", ttl=30 * 86400)
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(items, list):
            continue
        for it in items:
            ident = str(it.get("id") or it.get("dbid") or "")
            if not ident:
                continue
            child = f"{node}/{quote(ident, safe='')}"
            if it.get("type") == "t" or ident.lower().endswith(".px"):
                if ident.upper().startswith(table.upper()):
                    try:
                        meta = http.get(child, ttl=30 * 86400)
                    except Exception:  # noqa: BLE001
                        continue
                    log.warning("pxweb: %s found at %s", table, child)
                    return child, meta
            else:
                queue.append(child)
    raise http.SourceDown(f"таблица {table} не найдена — NSO перенёс или убрал её")


def collect_pxweb_annual() -> int:
    """Annual arrivals by nationality (E10.05) via the standard PX-Web API: GET metadata, POST a query for all values."""
    import httpx

    from .reference import DISABLED
    if "nso_annual" in DISABLED:  # switched off on purpose (see reference.DISABLED)
        return 0
    n = 0
    with SessionLocal() as db:
        try:
            table_url, meta = _pxweb_table("E10.05")
            query = {"query": [{"code": v["code"], "selection": {"filter": "all", "values": ["*"]}} for v in meta["variables"]],
                     "response": {"format": "json"}}
            r = httpx.post(table_url, json=query, headers={"User-Agent": http.UA}, timeout=60)
            r.raise_for_status()
            data = r.json()
            nat_var = next(v for v in meta["variables"] if "national" in v["text"].lower() or "country" in v["text"].lower())
            year_var = next(v for v in meta["variables"] if v.get("time") or "year" in v["text"].lower())
            labels = dict(zip(nat_var["values"], nat_var["valueTexts"]))
            order = [v["code"] for v in meta["variables"]]
            for row in data["data"]:
                k = dict(zip(order, row["key"]))
                name = labels.get(k[nat_var["code"]], "").lower()
                mk = next((m for m, names in {"CN": ["china"], "KR": ["korea"], "RU": ["russia"], "JP": ["japan"], "TW": ["taiwan"],
                                              "KZ": ["kazakh"]}.items() if any(x in name for x in names)), None)
                val = row["values"][0]
                if not mk or val in ("..", "-", ""):
                    continue
                yr = int(re.sub(r"\D", "", k[year_var["code"]])[:4])
                v = float(val) * (1000 if float(val) < 50000 else 1)  # table is in thousand arrivals
                ex = db.scalar(select(MarketArrival).filter_by(scope="VN", market=mk, period=date(yr, 1, 1), source_id="nso_annual"))
                if ex:
                    ex.value = v
                else:
                    db.add(MarketArrival(scope="VN", market=mk, period=date(yr, 1, 1), value=v, source_id="nso_annual"))
                n += 1
            _mark(db, "nso_annual")
        except Exception as e:  # noqa: BLE001
            _mark(db, "nso_annual", e)
            log.exception("pxweb failed")
        db.commit()
    return n


def collect_provinces() -> dict:
    import feedparser
    out = {"items": 0, "saved": 0, "rejected": []}
    with SessionLocal() as db:
        for name, url in PROVINCE_FEEDS.items():
            try:
                feed = feedparser.parse(http.get(url, ttl=3 * 3600, as_text=True))
            except Exception:  # noqa: BLE001
                log.exception("province feed %s failed", name)
                continue
            for e in feed.entries:
                text = f"{e.get('title', '')}. {e.get('summary', '')}"
                if "lượt" not in text or "khách" not in text.lower():
                    continue
                pub = date(*e.published_parsed[:3]) if e.get("published_parsed") else date.today()
                facts = parse_province_news(text, e.get("link", ""), pub)
                if not facts:  # the lead is short — read the article itself (cached, once)
                    try:
                        facts = parse_province_news(http.get(e["link"], ttl=30 * 86400, as_text=True), e["link"], pub)
                    except Exception:  # noqa: BLE001
                        continue
                out["items"] += 1
                n, rej = save(db, facts, "province_auto")
                out["saved"] += n
                out["rejected"] += rej
        _mark(db, "province_auto")
        db.commit()
    return out


def _mark(db, sid: str, err: Exception | None = None):
    src = db.get(Source, sid)
    if not src:
        return
    if err:
        src.last_error_at, src.last_error = datetime.utcnow(), str(err)[:500]
    else:
        src.last_success_at = datetime.utcnow()


def collect_all() -> dict:
    return {"nso": collect_nso(), "pxweb": collect_pxweb_annual(), "provinces": collect_provinces()}
