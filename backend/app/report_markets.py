"""One report per source market (Russia, Korea, China, Kazakhstan, Japan, Taiwan): what is happening there and what
it means for Vietnamese venues. Built from data the service already collects — nothing new is fetched here:

* the national outlook and its parts (signal layer of the Vietnam report),
* where in Vietnam these guests go (each city's market mix) and the outlook there,
* weather at home vs normal (NASA POWER + MET Norway), interest in Vietnam on Wikipedia in their language,
  currency vs the dong (Bank of Russia), tone of their media on Vietnam (GDELT) — as time series for charts,
* holidays at home in the next months, news about this market, flights from there (if AeroDataBox is connected),
* yearly arrivals from that country (official statistics).
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

import pandas as pd
from sqlalchemy import func, select

from .events.catalog import MARKET_HOLIDAYS
from .events.engine import when_text
from .forecast import markets_model as mm
from .i18n import LANGS, L, compact, dec, pct
from .ingest.markets import MARKETS, SEARCH_TERMS, market_name, place_name
from .models import FlightArrival, NewsEvent

FLAGS = {"RU": "🇷🇺", "KR": "🇰🇷", "CN": "🇨🇳", "KZ": "🇰🇿", "JP": "🇯🇵", "TW": "🇹🇼"}
CCY_NAME = {"RUB": L("рубль", "rouble", "rúp"), "KRW": L("вона", "won", "won"), "CNY": L("юань", "yuan", "nhân dân tệ"),
            "KZT": L("тенге", "tenge", "tenge"), "JPY": L("иена", "yen", "yên"), "TWD": L("тайваньский доллар", "Taiwan dollar", "Đài tệ")}


def _r(x, nd=1):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), nd)


def _series(st: mm.SignalStore, key: str, since: pd.Timestamp, freq: str | None = None, how: str = "mean", fc: bool = False):
    s = st.get(key)
    if fc and key in st.fc:
        f = st.fc[key]
        s = pd.concat([s, f[f.index > (s.index.max() if len(s) else f.index.min() - pd.Timedelta(days=1))]])
    s = s[s.index >= since]
    if freq and len(s):
        s = getattr(s.resample(freq), how)()
    return s


def _weather(st, m: str, today: pd.Timestamp) -> dict:
    key = f"wx:{m}:temp_anom"
    obs = _series(st, key, today - pd.Timedelta(days=60))
    fc = st.fc.get(key, pd.Series(dtype=float))
    fc = fc[(fc.index >= today) & (fc.index <= today + pd.Timedelta(days=10))]
    last14 = obs[obs.index >= today - pd.Timedelta(days=14)]
    nxt = fc[fc.index < today + pd.Timedelta(days=9)]
    return {
        "now_c": _r(last14.mean()) if len(last14) else None,
        "next_c": _r(nxt.mean()) if len(nxt) else None,
        "places": [place_name(p[0]) for p in MARKETS[m]["wx"]],
        "points": [{"t": d.strftime("%Y-%m-%d"), "v": _r(v)} for d, v in obs.items()]
                  + [{"t": d.strftime("%Y-%m-%d"), "v": _r(v), "fc": True} for d, v in fc.items()],
        "demo": st.demo.get(key, False),
    }


def _interest(st, m: str, today: pd.Timestamp, city_items: list[dict]) -> dict:
    key = f"search:{m}:VN"
    s = st.get(key)
    weekly = s[s.index >= today - pd.Timedelta(days=7 * 54)].resample("W").sum().iloc[:-1] if len(s) else s
    pts = []
    for d, v in weekly.iloc[-26:].items():
        ly = s[(s.index > d - pd.DateOffset(years=1) - pd.Timedelta(days=7)) & (s.index <= d - pd.DateOffset(years=1))]
        pts.append({"t": d.strftime("%Y-%m-%d"), "v": _r(v, 0), "ly": _r(ly.sum(), 0) if len(ly) >= 5 else None})
    last4 = sum(p["v"] or 0 for p in pts[-4:])
    ly4 = sum(p["ly"] or 0 for p in pts[-4:]) if all(p["ly"] for p in pts[-4:]) else None
    lang = MARKETS[m]["search"]
    return {
        "wiki": lang, "term": SEARCH_TERMS.get(lang or "", {}).get("VN"), "points": pts,
        "yoy_pct": _r((last4 / ly4 - 1) * 100) if ly4 else None,
        "by_city": sorted([{"iata": c["iata"], "name": c["name"], "yoy_pct": c["search_yoy"], "term": c["term"]}
                           for c in city_items if c.get("search_yoy") is not None], key=lambda x: -(x["yoy_pct"] or 0)),
        "demo": st.demo.get(key, False),
    }


def _fx(st, m: str, today: pd.Timestamp) -> dict:
    key = f"fx:{m}"
    s = _series(st, key, today - pd.Timedelta(days=400))
    w = s.resample("W").mean() if len(s) else s
    now = s.iloc[-7:].mean() if len(s) else None
    ly = s[(s.index >= today - pd.DateOffset(years=1) - pd.Timedelta(days=7)) & (s.index < today - pd.DateOffset(years=1))]
    m3 = s[(s.index >= today - pd.Timedelta(days=97)) & (s.index < today - pd.Timedelta(days=90))]
    return {
        "ccy": MARKETS[m]["ccy"], "ccy_name": CCY_NAME[MARKETS[m]["ccy"]],
        "now": _r(now, 2), "yoy_pct": _r((now / ly.mean() - 1) * 100) if now and len(ly) else None,
        "m3_pct": _r((now / m3.mean() - 1) * 100) if now and len(m3) else None,
        "points": [{"t": d.strftime("%Y-%m-%d"), "v": _r(v, 3)} for d, v in w.items()],
        "demo": st.demo.get(key, False),
    }


def _tone(st, m: str, today: pd.Timestamp) -> dict:
    key = f"news:{m}:tone"
    s = _series(st, key, today - pd.Timedelta(days=365))
    w = s.resample("W").mean() if len(s) else s
    last30 = s[s.index >= today - pd.Timedelta(days=30)]
    return {"now": _r(last30.mean(), 2) if len(last30) else None, "mean_year": _r(s.mean(), 2) if len(s) else None,
            "delta": _r(last30.mean() - s.mean(), 2) if len(last30) and len(s) else None,
            "points": [{"t": d.strftime("%Y-%m-%d"), "v": _r(v, 2)} for d, v in w.iloc[-26:].items()],
            "demo": st.demo.get(key, False)}


def _news(db, m: str, today: date) -> list[dict]:
    q = (select(NewsEvent).where(NewsEvent.market == m, NewsEvent.published_at >= today - timedelta(days=120))
         .order_by(NewsEvent.published_at.desc()).limit(12))
    return [{"id": n.id, "date": n.published_at.strftime("%Y-%m-%d"), "type": n.event_type, "impact": n.impact_score,
             "title": {"ru": n.title_ru, "en": n.title_en, "vi": n.title_en}, "summary": {"ru": n.summary_ru, "en": n.summary_en, "vi": n.summary_en},
             "url": n.source_url, "source": n.source_name, "demo": n.source_id.startswith("demo_")} for n in db.scalars(q).all()]


def _flights(db, m: str, today: date) -> dict | None:
    origins = MARKETS[m]["origins"]
    rows = db.execute(select(FlightArrival.airport_iata, func.sum(FlightArrival.flight_count), FlightArrival.source_id)
                      .where(FlightArrival.origin_country.in_(origins), FlightArrival.date_hour >= today - timedelta(days=30))
                      .group_by(FlightArrival.airport_iata, FlightArrival.source_id)).all()
    if not rows:
        return None
    by = {}
    demo = True
    for a, n, src in rows:
        by[a] = by.get(a, 0) + n
        demo = demo and src.startswith("demo")
    tot = sum(by.values())
    return {"total_30d": tot, "demo": demo,
            "by_airport": sorted([{"iata": a, "flights": n, "share": _r(n / tot * 100)} for a, n in by.items()], key=lambda x: -x["flights"])}


def _holidays(m: str, today: date) -> list[dict]:
    out = []
    for h in MARKET_HOLIDAYS:
        if h["market"] != m:
            continue
        for a, b, conf, url in h["dates"]:
            if b >= today and a <= today + timedelta(days=200):
                out.append({"key": h["key"], "name": h["name"], "about": h["about"], "start": a.isoformat(), "end": b.isoformat(),
                            "days": (b - a).days + 1, "when": when_text(a, b), "confidence": conf, "url": url,
                            "in_days": (a - today).days})
    return sorted(out, key=lambda x: x["start"])


def _summary(m: str, o: dict, wx: dict, it: dict, fx: dict, tone: dict, hol: list[dict], cities: list[dict], lang: str) -> list[str]:
    """3–5 short sentences: the verdict first, then the reasons, then the next holiday."""
    nm = MARKETS[m]
    name = market_name(m)[lang]
    v = o.get("30")
    out = []
    if v is not None:
        word = {"ru": ("больше обычного", "меньше обычного", "как обычно"), "en": ("more than usual", "fewer than usual", "about as usual"),
                "vi": ("nhiều hơn thường lệ", "ít hơn thường lệ", "tương đương thường lệ")}[lang][0 if v >= 2 else 1 if v <= -2 else 2]
        out.append({"ru": f"В ближайшие 30 дней гостей из {nm['ru_gen']} ожидается {word} ({pct(v)}).",
                    "en": f"Over the next 30 days expect {word} guests from {name} ({pct(v)}).",
                    "vi": f"Trong 30 ngày tới, dự kiến khách từ {name} {word} ({pct(v)})."}[lang])
    if wx.get("now_c") is not None and abs(wx["now_c"]) >= 1:
        a = wx["now_c"]
        place = wx["places"][0][lang]
        out.append({"ru": f"Дома {'холоднее' if a < 0 else 'теплее'} нормы на {dec(abs(a), lang)} °C ({place} и др.) — "
                          + ("это подталкивает к поездкам на тёплое море." if a < 0 else "желание уехать к морю слабее обычного."),
                    "en": f"At home it is {dec(abs(a), lang)} °C {'colder' if a < 0 else 'warmer'} than normal ({place} and others) — "
                          + ("that pushes people towards a warm beach." if a < 0 else "the urge to fly to the sea is weaker than usual."),
                    "vi": f"Tại nước họ thời tiết {'lạnh' if a < 0 else 'ấm'} hơn bình thường {dec(abs(a), lang)} °C ({place} và các nơi khác) — "
                          + ("điều này thúc đẩy nhu cầu đi biển ấm." if a < 0 else "nhu cầu đi biển thấp hơn thường lệ.")}[lang])
    if it.get("yoy_pct") is not None and abs(it["yoy_pct"]) >= 5:
        y = it["yoy_pct"]
        out.append({"ru": f"Интерес к Вьетнаму в Википедии на их языке {pct(y)} к прошлому году — {'спрос растёт' if y > 0 else 'спрос остывает'}.",
                    "en": f"Interest in Vietnam on Wikipedia in their language is {pct(y)} vs last year — demand is {'growing' if y > 0 else 'cooling'}.",
                    "vi": f"Lượt xem về Việt Nam trên Wikipedia bằng tiếng của họ {pct(y)} so với năm trước — nhu cầu {'đang tăng' if y > 0 else 'đang giảm'}."}[lang])
    if fx.get("yoy_pct") is not None and abs(fx["yoy_pct"]) >= 3:
        y = fx["yoy_pct"]
        c = fx["ccy_name"][lang]
        out.append({"ru": f"{c.capitalize()} к донгу {pct(y)} за год — поездка стала {'дешевле' if y > 0 else 'дороже'}.",
                    "en": f"The {c} is {pct(y)} vs the dong over the year — the trip got {'cheaper' if y > 0 else 'more expensive'}.",
                    "vi": f"Đồng {c} {pct(y)} so với VND trong một năm — chuyến đi trở nên {'rẻ hơn' if y > 0 else 'đắt hơn'}."}[lang])
    if tone.get("delta") is not None and abs(tone["delta"]) >= 0.5:
        better = tone["delta"] > 0
        out.append({"ru": f"Тон их СМИ о Вьетнаме {'лучше' if better else 'хуже'} обычного.",
                    "en": f"Their media cover Vietnam {'more positively' if better else 'more negatively'} than usual.",
                    "vi": f"Báo chí của họ đưa tin về Việt Nam {'tích cực' if better else 'tiêu cực'} hơn thường lệ."}[lang])
    if hol:
        h = hol[0]
        out.append({"ru": f"Ближайший праздник дома: {h['name']['ru']} ({h['when']['ru']}).",
                    "en": f"Next holiday at home: {h['name']['en']} ({h['when']['en']}).",
                    "vi": f"Kỳ nghỉ sắp tới tại nước họ: {h['name']['vi']} ({h['when']['vi']})."}[lang])
    if cities:
        top = ", ".join(c["name"][lang] for c in cities[:3])
        out.append({"ru": f"Больше всего их в городах: {top}.", "en": f"Most of them go to {top}.",
                    "vi": f"Họ đến nhiều nhất: {top}."}[lang])
    return out


def _tips(m: str, o: dict, hol: list[dict], lang: str) -> list[str]:
    nm = MARKETS[m]
    v = o.get("30") or 0
    langname = {"RU": L("русском", "Russian", "tiếng Nga"), "KR": L("корейском", "Korean", "tiếng Hàn"),
                "CN": L("китайском", "Chinese", "tiếng Trung"), "KZ": L("русском и казахском", "Russian and Kazakh", "tiếng Nga và tiếng Kazakh"),
                "JP": L("японском", "Japanese", "tiếng Nhật"), "TW": L("китайском (традиционные иероглифы)", "Traditional Chinese", "tiếng Trung phồn thể")}[m][lang]
    out = [{"ru": f"Меню, вывеска и соцсети на {langname} языке заметно повышают конверсию этих гостей.",
            "en": f"A menu, signage and socials in {langname} noticeably lift conversion with these guests.",
            "vi": f"Thực đơn, biển hiệu và mạng xã hội bằng {langname} giúp thu hút nhóm khách này rõ rệt."}[lang]]
    if v >= 3:
        out.append({"ru": "Поток растёт: подготовьте персонал, который может объясниться с этими гостями, и позиции, которые они чаще заказывают.",
                    "en": "The flow is growing: plan staff who can talk to these guests and stock what they order most.",
                    "vi": "Lượng khách đang tăng: chuẩn bị nhân viên có thể giao tiếp với nhóm khách này và các món họ hay gọi."}[lang])
    elif v <= -3:
        out.append({"ru": "Поток ниже обычного: не закупайте под этих гостей впрок, перенесите акцент на другие рынки.",
                    "en": "The flow is below usual: don't overstock for these guests; shift focus to other markets.",
                    "vi": "Lượng khách thấp hơn thường lệ: không nhập hàng dự trữ cho nhóm khách này, chuyển trọng tâm sang thị trường khác."}[lang])
    if hol and hol[0]["in_days"] <= 45:
        h = hol[0]
        out.append({"ru": f"К празднику «{h['name']['ru']}» ({h['when']['ru']}) запустите рекламу заранее — решения о поездке принимают за 2–4 недели.",
                    "en": f"Ahead of «{h['name']['en']}» ({h['when']['en']}), start ads early — trips are decided 2–4 weeks before.",
                    "vi": f"Trước dịp «{h['name']['vi']}» ({h['when']['vi']}), hãy chạy quảng cáo sớm — khách quyết định chuyến đi trước 2–4 tuần."}[lang])
    return out


def build_market(db, m: str, today: date, payloads: dict[str, dict], st: mm.SignalStore) -> dict:
    t = pd.Timestamp(today)
    vn = payloads.get("VN") or {}
    item = next((x for x in (vn.get("markets") or {}).get("items", []) if x["code"] == m), None)
    outlook = (item or {}).get("outlook_pct") or {}
    cities = []
    city_search = []
    for iata, p in payloads.items():
        if iata in ("VN", "INDEX") or not p.get("markets"):
            continue
        it = next((x for x in p["markets"]["items"] if x["code"] == m), None)
        if not it:
            continue
        intl = (p["markets"].get("intl_share") or 0) / 100
        cities.append({"iata": iata, "name": p["city"]["name"], "mix_pct": it["mix_pct"], "share_of_all_pct": _r(it["mix_pct"] * intl),
                       "outlook_pct": it["outlook_pct"], "mix_source": p["markets"]["mix_source"]})
        city_search.append({"iata": iata, "name": p["city"]["name"], "search_yoy": it["signals"]["search"]["yoy_pct"],
                            "term": it["signals"]["search"]["term"]})
    cities.sort(key=lambda c: -(c["mix_pct"] or 0))
    wx, it_, fx, tone = _weather(st, m, t), _interest(st, m, t, city_search), _fx(st, m, t), _tone(st, m, t)
    hol = _holidays(m, today)
    years = next((x["years"] for x in (vn.get("history") or {}).get("by_market", []) if x["code"] == m), [])
    demo = any(x.get("demo") for x in (wx, it_, fx, tone))
    return {
        "scope": f"M-{m}", "kind": "market", "code": m, "flag": FLAGS.get(m, ""), "name": market_name(m),
        "generated_at": datetime.utcnow().isoformat() + "Z", "data_mode": "demo" if demo else vn.get("data_mode", "mixed"),
        "national_mix_pct": (item or {}).get("mix_pct"), "outlook_pct": outlook, "parts_30": (item or {}).get("parts_30"),
        "cities": cities, "weather": wx, "interest": it_, "fx": fx, "tone": tone, "holidays": hol,
        "news": _news(db, m, today), "flights": _flights(db, m, today), "years": years,
        "summary": {l: _summary(m, outlook, wx, it_, fx, tone, hol, cities, l) for l in LANGS},
        "tips": {l: _tips(m, outlook, hol, l) for l in LANGS},
        "sources": vn.get("sources", []),
    }


def market_index(markets: dict[str, dict]) -> list[dict]:
    return [{"code": m, "flag": p["flag"], "name": p["name"], "mix_pct": p["national_mix_pct"],
             "outlook_30": (p["outlook_pct"] or {}).get("30"), "temp_c": p["weather"]["now_c"],
             "interest_yoy": p["interest"]["yoy_pct"], "fx_yoy": p["fx"]["yoy_pct"],
             "next_holiday": p["holidays"][0] if p["holidays"] else None,
             "top_cities": [c["iata"] for c in p["cities"][:3]]}
            for m, p in sorted(markets.items(), key=lambda x: -(x[1]["national_mix_pct"] or 0))]
