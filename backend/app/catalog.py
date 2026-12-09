"""Public catalogue of every data source the service reads: link, what it gives, licence, how often it is read and
what it feeds. Used by reports (links next to each block) and by the «Источники» page. One place to edit."""
from datetime import datetime, timedelta

from sqlalchemy import select

from .ingest.official import PROVINCE_FEEDS
from .ingest.reference import DISABLED
from .ingest.rss import FEEDS
from .models import City, NewsEvent, Source

L = lambda ru, en: {"ru": ru, "en": en}  # noqa: E731

GROUPS = {
    "stats": L("Официальная статистика", "Official statistics"),
    "signals": L("Сигналы стран-источников", "Source-market signals"),
    "news": L("Новости и события", "News and events"),
    "flights": L("Авиасообщение", "Air traffic"),
    "holidays": L("Календарь", "Calendar"),
}

CATALOG: dict[str, dict] = {
    "nso_auto": dict(url="https://www.nso.gov.vn/", group="stats", license=L("открытые гос. данные", "open government data"),
                     freq=L("ежедневно 06:10, отчёт выходит ~6-го числа", "daily 06:10; the report is out around the 6th"),
                     gives=L("Ежемесячные международные прибытия по стране и по рынкам (Cục Thống kê, Минфин Вьетнама)",
                             "Monthly international arrivals for the country and by market (General Statistics Office)"),
                     feeds=L("история, сезонность, прогноз страны", "history, seasonality, country forecast")),
    "nso_annual": dict(url="https://pxweb.nso.gov.vn/pxweb/en/", group="stats", license=L("открытые гос. данные", "open government data"),
                       freq=L("ежедневная проверка, данные раз в год", "checked daily, updated yearly"),
                       gives=L("Годовые прибытия по странам (база PX-Web)", "Annual arrivals by nationality (PX-Web database)"),
                       feeds=L("доли рынков, эластичности", "market shares, elasticities")),
    "province_auto": dict(url="https://baokhanhhoa.vn/du-lich", group="stats", license=L("цитирование прессы", "press citation"),
                          freq=L("каждые 6 часов", "every 6 hours"),
                          gives=L("Месячные цифры провинций из отчётов департаментов туризма в прессе",
                                  "Provincial monthly figures quoted from tourism department reports in the press"),
                          feeds=L("история и прогноз городов", "city history and forecasts")),
    "official_seed": dict(url="https://www.nso.gov.vn/", group="stats", license=L("открытые гос. данные", "open government data"),
                          freq=L("при установке", "at install"),
                          gives=L("Проверенные вручную официальные цифры 2019–2026 со ссылками на публикации",
                                  "Hand-checked official figures 2019–2026 with links to publications"),
                          feeds=L("опорные точки калибровки", "calibration anchors")),
    "csv_upload": dict(url=None, group="stats", license=L("ваши данные", "your data"), freq=L("вручную", "manual"),
                       gives=L("Цифры, загруженные владельцем (CSV по шаблону)", "Figures uploaded by the owner (CSV template)"),
                       feeds=L("история и прогноз", "history and forecast")),
    "gso": dict(url="https://www.gso.gov.vn/", group="stats", license=L("открытые гос. данные", "open government data"),
                freq=L("ежемесячно", "monthly"), gives=L("Исторические отчёты статистики (архив)", "Historical statistical reports (archive)"),
                feeds=L("история", "history")),
    "bvhttdl": dict(url="https://bvhttdl.gov.vn/", group="stats", license=L("открытые гос. данные", "open government data"),
                    freq=L("ежемесячно", "monthly"), gives=L("Отчёты министерства культуры, спорта и туризма", "Ministry of Culture, Sports and Tourism reports"),
                    feeds=L("история", "history")),
    "met_norway": dict(url="https://api.met.no/", group="signals", license=L("CC BY 4.0", "CC BY 4.0"),
                       freq=L("ежедневно 03:40", "daily 03:40"),
                       gives=L("Прогноз погоды на 9 дней в городах Вьетнама и стран-источников", "9-day weather forecast in Vietnam and in source countries"),
                       feeds=L("дождь в городе, холод дома", "rain at destination, cold at home")),
    "nasa_power": dict(url="https://power.larc.nasa.gov/", group="signals", license=L("открытые данные NASA", "NASA open data"),
                       freq=L("ежедневно 03:40", "daily 03:40"),
                       gives=L("Фактическая температура и климатическая норма", "Observed temperature and climate normals"),
                       feeds=L("аномалия температуры в стране гостя", "temperature anomaly in the guest's country")),
    "cbr": dict(url="https://www.cbr.ru/currency_base/daily/", group="signals", license=L("открытые данные ЦБ РФ", "Bank of Russia open data"),
                freq=L("ежедневно 03:40", "daily 03:40"),
                gives=L("Курсы рубля, воны, юаня, тенге, иены к донгу", "RUB, KRW, CNY, KZT, JPY rates vs the dong"),
                feeds=L("дешевле поездка — больше поездок", "cheaper trip → more trips")),
    "wikipedia": dict(url="https://wikimedia.org/api/rest_v1/", group="signals", license=L("CC0 (просмотры), CC BY-SA (тексты)", "CC0 (pageviews), CC BY-SA (text)"),
                      freq=L("ежедневно; маршруты по понедельникам", "daily; routes on Mondays"),
                      gives=L("Сколько людей в каждой стране читают о городе (на своём языке) и список авиамаршрутов аэропорта",
                              "How many people in each country read about the city in their language, and the airport's route list"),
                      feeds=L("интерес к направлению (замена платных поисковых трендов)", "destination interest (free stand-in for search trends)")),
    "gdelt": dict(url="https://www.gdeltproject.org/", group="signals", license=L("открытые данные", "open data"),
                  freq=L("ежедневно 03:40", "daily 03:40"),
                  gives=L("Тон и объём публикаций о Вьетнаме в СМИ каждой страны", "Tone and volume of coverage of Vietnam in each country's media"),
                  feeds=L("тон новостей", "news tone")),
    "rss": dict(url="https://vnexpress.net/du-lich", group="news", license=L("заголовок + ссылка на оригинал", "headline + link to the original"),
                freq=L("каждые 30 минут", "every 30 minutes"),
                gives=L("Новости о визах, рейсах, фестивалях, погоде; классифицируются правилами", "News on visas, flights, festivals, weather; rule-based classification"),
                feeds=L("события и их влияние", "events and their impact")),
    "aerodatabox": dict(url="https://aerodatabox.com/", group="flights", license=L("бесплатный тариф, по желанию", "free tier, optional"),
                        freq=L("2 раза в сутки в пределах лимита", "twice a day within the quota"),
                        gives=L("Прилёты по аэропортам и странам вылета", "Arrivals by airport and origin country"),
                        feeds=L("прилёты, доли рынков", "arrivals, market shares")),
    "holidays": dict(url="https://en.wikipedia.org/wiki/Public_holidays_in_Vietnam", group="holidays", license=L("справочник", "reference"),
                     freq=L("при установке", "at install"), gives=L("Праздники Вьетнама и стран-источников, местные фестивали", "Holidays in Vietnam and source countries, local festivals"),
                     feeds=L("календарные эффекты", "calendar effects")),
}
DEMO = dict(url=None, group=None, license=L("синтетические", "synthetic"), freq=L("—", "—"),
            gives=L("Заглушка, пока реальный источник не подключён; помечена на сайте", "Placeholder until the real source is connected; labelled on the site"),
            feeds=L("—", "—"))

FEED_NAMES = {"vnexpress": "VnExpress — Du lịch", "tuoitre": "Tuổi Trẻ — Du lịch", "vietnamplus": "VietnamPlus — Du lịch",
              "ator": "АТОР (Россия)", "yonhap_en": "Yonhap (Корея)", "baokhanhhoa": "Báo Khánh Hòa — Du lịch",
              "vnexpress_dulich": "VnExpress — Du lịch", "vneconomy_dulich": "VnEconomy — Du lịch"}


def describe(src_id: str) -> dict:
    base = CATALOG.get(src_id) or CATALOG.get(src_id.removesuffix("_ytd")) or (DEMO if src_id.startswith("demo") else {})
    return {k: base.get(k) for k in ("url", "license", "freq", "gives", "feeds")}


def feeds() -> list[dict]:
    seen, out = set(), []
    for kind, d in (("news", FEEDS), ("stats", PROVINCE_FEEDS)):
        for k, url in d.items():
            if url in seen:
                continue
            seen.add(url)
            out.append({"id": k, "name": FEED_NAMES.get(k, k), "url": url, "kind": kind})
    return out


def sources_page(db, days: int = 120) -> dict:
    """Payload for the «Источники» page: every source with status, the feeds read, and the recent news archive."""
    rows = []
    for s in db.scalars(select(Source)).all():
        if s.id.endswith("_ytd"):
            continue  # helper rows of the same publication
        off = DISABLED.get(s.id)
        err = not off and bool(s.last_error_at and (not s.last_success_at or s.last_error_at > s.last_success_at))
        rows.append({"id": s.id, "name": s.name, "kind": s.kind, "demo": s.is_demo, **describe(s.id), "disabled": off,
                     "group": (CATALOG.get(s.id) or {}).get("group") or s.kind,
                     "updated_at": s.last_success_at.isoformat() + "Z" if s.last_success_at else None,
                     "error": err, "connected": bool(s.last_success_at) or s.is_demo})
    cities = {c.id: {"iata": c.iata, "name": {"ru": c.name_ru, "en": c.name_en}} for c in db.scalars(select(City))}
    since = datetime.utcnow() - timedelta(days=days)
    news = [{"id": n.id, "date": n.published_at.strftime("%Y-%m-%d"), "type": n.event_type, "impact": n.impact_score,
             "title": {"ru": n.title_ru, "en": n.title_en}, "summary": {"ru": n.summary_ru, "en": n.summary_en},
             "url": n.source_url, "source": n.source_name, "demo": n.source_id.startswith("demo_"), "market": n.market,
             "city": cities.get(n.city_id)}
            for n in db.scalars(select(NewsEvent).where(NewsEvent.published_at >= since).order_by(NewsEvent.published_at.desc()).limit(300))]
    return {"generated_at": datetime.utcnow().isoformat() + "Z", "groups": GROUPS, "sources": rows, "feeds": feeds(), "news": news}
