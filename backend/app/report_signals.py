"""Applies the market signal layer to a report payload built from the Prophet baseline."""
from __future__ import annotations

import math
from datetime import date, timedelta

import pandas as pd

from .forecast import markets_model as mm
from .ingest.markets import MARKETS
from .i18n import LANGS, L, dec
from .ingest.markets import market_name
from .nlg import templates as T

FAMILY_LABEL = {
    "search": L("интерес (Википедия)", "interest (Wikipedia)", "mức quan tâm (Wikipedia)"),
    "temp": L("погода дома", "home weather", "thời tiết tại nước họ"),
    "fx": L("курс к донгу", "FX vs VND", "tỷ giá so với VND"),
    "tone": L("тон новостей", "news tone", "sắc thái tin tức"),
    "holiday": L("праздники дома", "home holidays", "kỳ nghỉ lễ tại nước họ"),
    "events": L("события", "events", "sự kiện"),
}


def _r(x, nd=1):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), nd)


def _signal_label(o: mm.MarketOutlook, family: str, lang: str) -> str:
    name = market_name(o.market)[lang]
    r = o.raw
    if family == "search" and r["search"]["yoy_pct"] is not None:
        term = r["search"]["term"]
        wiki = r["search"]["engine"] or ""
        v = T._pct(r["search"]["yoy_pct"])
        acc = r["search"].get("accel_pct")
        before = None
        if acc is not None and abs(acc) >= 5:
            before = T._pct((1 + r["search"]["yoy_pct"] / 100) / (1 + acc / 100) * 100 - 100)
        if lang == "ru":
            return f"{name}: интерес к «{term}» в Википедии ({wiki}) {v} г/г" + (f" (до этого {before})" if before else "")
        if lang == "vi":
            return f"{name}: lượt xem «{term}» trên Wikipedia ({wiki}) {v} so với năm trước" + (f" (trước đó {before})" if before else "")
        return f"{name}: interest in «{term}» on Wikipedia ({wiki}) {v} YoY" + (f" (was {before})" if before else "")
    if family == "temp" and r["temp"]["anom_c"] is not None:
        a = r["temp"]["anom_c"]
        place = r["temp"]["places"][0][lang]
        deg = dec(abs(a), lang, 1)
        if lang == "ru":
            return f"{name}: {'холоднее' if a < 0 else 'теплее'} нормы на {deg} °C ({place} и др.)"
        if lang == "vi":
            return f"{name}: {'lạnh hơn' if a < 0 else 'ấm hơn'} bình thường {deg} °C ({place} và các nơi khác)"
        return f"{name}: {deg} °C {'colder' if a < 0 else 'warmer'} than normal ({place} and others)"
    if family == "fx" and r["fx"]["yoy_pct"] is not None:
        v = T._pct(r["fx"]["yoy_pct"])
        ccy = r["fx"]["ccy"]
        return {"ru": f"{name}: {ccy} к донгу {v} г/г", "en": f"{name}: {ccy} vs VND {v} YoY",
                "vi": f"{name}: {ccy} so với VND {v} so với năm trước"}[lang]
    if family == "tone" and r["tone"]["delta"] is not None:
        better = r["tone"]["delta"] > 0
        return {"ru": f"{name}: тон новостей о Вьетнаме {'улучшился' if better else 'ухудшился'}",
                "en": f"{name}: news tone on Vietnam {'improved' if better else 'worsened'}",
                "vi": f"{name}: tin tức về Việt Nam {'tích cực hơn' if better else 'tiêu cực hơn'}"}[lang]
    if family == "holiday":
        return {"ru": f"{name}: сдвиг праздников", "en": f"{name}: holiday calendar shift",
                "vi": f"{name}: lịch nghỉ lễ thay đổi so với năm trước"}[lang]
    if family == "events" and o.events:
        e = max(o.events, key=lambda x: abs(x["impact"]) * x["weight"])
        return f"{name}: {e['title'].get(lang) or e['title']['en']}"
    return f"{name}: {FAMILY_LABEL[family][lang]}"


def apply(payload: dict, db, st: mm.SignalStore, fit: mm.Fit, today: date, iata: str | None, city_id: int | None,
          flights_by_country: pd.Series | None, intl_share: float, beach: bool) -> None:
    if not payload.get("horizons"):
        return
    mix, src = mm.market_mix(db, city_id, iata or "VN", flights_by_country)
    if not mix:
        return
    outs = mm.outlook(db, st, fit, mix, src, today, iata)
    rain = None
    if iata and f"wx:{iata}:rain" in st.fc:
        fc = st.fc[f"wx:{iata}:rain"]
        rain = float(fc[(fc.index >= pd.Timestamp(today)) & (fc.index < pd.Timestamp(today) + pd.Timedelta(days=7))].sum())
    adj = mm.city_adjustment(outs, intl_share, rain, beach, fit)
    name = payload["city"]["name"]
    for h_key, hz in payload["horizons"].items():
        h = int(h_key)
        a = adj[h]
        f = 1 + a["pct"]
        base_point, base_lo, base_hi = hz["point"], hz["lo80"], hz["hi80"]
        hw = max((base_hi - base_lo) / 2, 1.0)
        w = math.sqrt(hw ** 2 + (a["sd"] * base_point) ** 2) / hw
        def band(p, lo, hi):
            return p * f, p * f - (p - lo) * f * w, p * f + (hi - p) * f * w
        hz["baseline_point"] = base_point
        hz["point"], hz["lo80"], hz["hi80"] = [round(x) for x in band(base_point, base_lo, base_hi)]
        _, hz["lo95"], hz["hi95"] = [round(x) for x in band(base_point, hz["lo95"], hz["hi95"])]
        hz["lo80"], hz["lo95"] = max(hz["lo80"], 0), max(hz["lo95"], 0)
        hz["halfwidth_pct"] = _r((hz["hi80"] - hz["lo80"]) / 2 / max(hz["point"], 1) * 100)
        for pt in hz["chart"]["points"]:
            if pt.get("forecast") is None:
                continue
            p = pt["forecast"]
            for lo_k, hi_k in (("lo80", "hi80"), ("lo95", "hi95")):
                if pt.get(lo_k) is not None:
                    _, lo, hi = band(p, pt[lo_k], pt[hi_k])
                    pt[lo_k], pt[hi_k] = max(round(lo), 0), round(hi)
            pt["forecast"] = round(p * f)
        hz["yoy_pct"] = _r((hz["point"] / hz["last_year"] - 1) * 100) if hz.get("last_year") else hz["yoy_pct"]
        hz["vs_normal_pct"] = _r((hz["point"] / hz["normal"] - 1) * 100) if hz.get("normal") else hz["vs_normal_pct"]
        hz["direction"] = "flat" if hz["yoy_pct"] is None else "up" if hz["yoy_pct"] > 3 else "down" if hz["yoy_pct"] < -3 else "flat"
        hz["verdict"] = {l: T.verdict(hz["direction"], l) for l in LANGS}
        hz["signal_adjustment"] = {"pct": _r(a["pct"] * 100, 2), "intl_pct": _r(a["intl_part"] * 100, 2),
                                   "rain_pct": _r(a["rain_part"] * 100, 2)}
        # signal drivers: per market, its contribution to the city split by family
        sig = []
        for o in outs:
            city_contrib = intl_share * o.mix * (math.exp(o.a[h]) - 1)
            tot = sum(o.parts[h].values()) or 1.0
            for fam, v in o.parts[h].items():
                c = city_contrib * v / tot
                if abs(c) >= 0.001:
                    sig.append({"key": f"signal:{o.market}:{fam}", "kind": "signal", "family": fam, "market": o.market,
                                "pct": _r(c * 100), **{f"label_{l}": _signal_label(o, fam, l) for l in LANGS}})
        if a["rain_part"]:
            sig.append({"key": "signal:rain", "kind": "signal", "family": "rain", "market": None, "pct": _r(a["rain_part"] * 100),
                        "label_ru": f"Дожди в прогнозе на 7 дней ({rain:.0f} мм)", "label_en": f"Rain in the 7-day forecast ({rain:.0f} mm)",
                        "label_vi": f"Dự báo mưa trong 7 ngày tới ({rain:.0f} mm)"})
        sig.sort(key=lambda d: -abs(d["pct"] or 0))
        hz["signal_drivers"] = sig[:4]
        low = hz["reliability"]["low"]
        top = [d for d in sig[:2]]
        for l in LANGS:
            text = T.summary(name, h, hz["point"], hz["yoy_pct"], hz["vs_normal_pct"], hz["drivers"], low, l)
            if top:
                lead = {"ru": "Сигналы стран-источников: ", "en": "Source-market signals: ", "vi": "Tín hiệu từ các thị trường nguồn: "}[l]
                text += " " + lead + "; ".join(f"{d['label_' + l]} ({T._pct(d['pct'])})" for d in top) + "."
            hz["summary"][l] = text
        strong = [o for o in outs if abs(o.a[h]) >= 0.05 and o.mix >= 0.08]
        for o in strong[:1]:
            up = o.a[h] > 0
            nm = MARKETS[o.market]
            v = T._pct(o.a[h] * 100)
            texts = {
                "ru": f"Гостей из {nm['ru_gen']} ожидается {'больше' if up else 'меньше'} обычного ({v}): "
                      + ("усильте предложение и соцсети на их языке." if up else "не закупайте под них впрок, сместите акцент на другие рынки."),
                "en": f"Expect {'more' if up else 'fewer'} guests from {nm['en']} than usual ({v}): "
                      + ("strengthen offers and socials in their language." if up else "don't overstock for them; shift focus to other markets."),
                "vi": f"Dự kiến khách từ {nm['vi']} {'nhiều' if up else 'ít'} hơn thường lệ ({v}): "
                      + ("tăng cường ưu đãi và mạng xã hội bằng tiếng của họ." if up else "không nên nhập hàng dự trữ cho nhóm khách này, hãy chuyển trọng tâm sang các thị trường khác."),
            }
            for l in LANGS:
                hz["recommendations"][l] = ([texts[l]] + hz["recommendations"][l])[:4]
    payload["markets"] = {
        "intl_share": _r(intl_share * 100), "mix_source": src,
        "fit": {"n": fit.n, "r2": _r(fit.r2, 2), "prior_weight": _r(fit.prior_weight, 2),
                "beta": {k: _r(v, 4) for k, v in fit.beta.items()}},
        "items": [{
            "code": o.market, "name": market_name(o.market),
            "mix_pct": _r(o.mix * 100), "outlook_pct": {str(h): _r((math.exp(o.a[h]) - 1) * 100) for h in (7, 30, 90)},
            "parts_30": {k: _r(v * 100, 2) for k, v in o.parts[30].items()},
            "signals": {k: {kk: (_r(vv) if isinstance(vv, float) else [_r(x, 2) for x in vv] if kk == "spark" else vv)
                            for kk, vv in v.items()} for k, v in o.raw.items()},
            "events": o.events[:3],
        } for o in outs],
    }
    # risk: political / visa / flight events and media tone, aggregated
    neg = [e for o in outs for e in o.events if e["impact"] < 0]
    tone_drop = [o for o in outs if (o.raw["tone"]["delta"] or 0) < -0.5 and o.mix >= 0.08]
    score = sum(abs(e["impact"]) * e["weight"] for e in neg) + 0.3 * len(tone_drop)
    payload["risk"] = {
        "level": "high" if score >= 0.8 else "medium" if score >= 0.3 else "low",
        "score": _r(score, 2),
        "items": sorted([{**e, "market": o.market, "market_name": market_name(o.market)}
                         for o in outs for e in o.events], key=lambda x: -abs(x["impact"]) * x["weight"])[:4],
        "tone_drops": [{"market": o.market, "name": market_name(o.market),
                        "delta": _r(o.raw["tone"]["delta"], 2)} for o in tone_drop],
    }
