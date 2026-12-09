"""Public catalogue of every data source the service reads: link, what it gives, licence, how often it is read and
what it feeds. Used by reports (links next to each block) and by the «Источники» page. One place to edit."""
from datetime import datetime, timedelta

from sqlalchemy import select

from .i18n import L
from .ingest.official import PROVINCE_FEEDS
from .ingest.reference import DISABLED
from .ingest.rss import FEEDS
from .models import City, NewsEvent, Source

GROUPS = {
    "stats": L("Официальная статистика", "Official statistics", "Số liệu thống kê chính thức"),
    "signals": L("Сигналы стран-источников", "Source-market signals", "Tín hiệu từ các thị trường nguồn"),
    "news": L("Новости и события", "News and events", "Tin tức và sự kiện"),
    "flights": L("Авиасообщение", "Air traffic", "Hàng không"),
    "holidays": L("Календарь", "Calendar", "Lịch lễ hội"),
}
OPEN_GOV = L("открытые гос. данные", "open government data", "dữ liệu mở của nhà nước")
DAILY_0340 = L("ежедневно 03:40", "daily 03:40", "hằng ngày lúc 03:40")

# Display names of the sources in every UI language (the `source` table keeps the Russian one)
TITLES = {
    "aerodatabox": L("AeroDataBox (бесплатный тариф)", "AeroDataBox (free plan)", "AeroDataBox (gói miễn phí)"),
    "holidays": L("Календарь праздников Вьетнама", "Vietnam holiday calendar", "Lịch nghỉ lễ Việt Nam"),
    "rss": L("RSS: VietnamPlus, VnExpress, Tuổi Trẻ", "RSS: VietnamPlus, VnExpress, Tuổi Trẻ", "RSS: VietnamPlus, VnExpress, Tuổi Trẻ"),
    "cbr": L("Банк России: курсы валют к донгу", "Bank of Russia: exchange rates vs the dong", "Ngân hàng Trung ương Nga: tỷ giá so với VND"),
    "gdelt": L("GDELT: тон новостей о Вьетнаме", "GDELT: news tone on Vietnam", "GDELT: sắc thái tin tức về Việt Nam"),
    "met_norway": L("MET Norway: прогноз погоды (CC BY 4.0)", "MET Norway: weather forecast (CC BY 4.0)", "MET Norway: dự báo thời tiết (CC BY 4.0)"),
    "nasa_power": L("NASA POWER: фактическая погода и нормы", "NASA POWER: observed weather and normals", "NASA POWER: thời tiết thực tế và mức trung bình"),
    "wikipedia": L("Википедия: интерес к направлениям и маршруты аэропортов", "Wikipedia: destination interest and airport routes",
                   "Wikipedia: mức quan tâm điểm đến và đường bay"),
    "bvhttdl": L("Портал открытых данных BVHTTDL", "Ministry of Culture, Sports and Tourism open data", "Cổng dữ liệu mở Bộ VHTTDL"),
    "csv_upload": L("Загрузка статистики (CSV)", "Statistics upload (CSV)", "Tải lên số liệu (CSV)"),
    "gso": L("GSO / Cục Thống kê", "GSO / General Statistics Office", "Tổng cục Thống kê (GSO)"),
    "nso_annual": L("Cục Thống kê PX-Web: годовые прибытия по странам", "Statistics Office PX-Web: annual arrivals by country",
                    "Cục Thống kê PX-Web: lượt khách theo quốc tịch hằng năm"),
    "nso_auto": L("Cục Thống kê: ежемесячные отчёты (автосбор)", "Statistics Office: monthly reports (auto-collected)",
                  "Cục Thống kê: báo cáo hằng tháng (tự động thu thập)"),
    "official_seed": L("Официальные данные 2025–2026 (проверенные публикации)", "Official figures 2025–2026 (checked publications)",
                       "Số liệu chính thức 2025–2026 (đã đối chiếu nguồn)"),
    "province_auto": L("Провинции: ежемесячные данные из прессы (автосбор)", "Provinces: monthly figures from the press (auto-collected)",
                       "Các tỉnh: số liệu hằng tháng từ báo chí (tự động thu thập)"),
    "events_calendar": L("Календарь мероприятий в городах", "City events calendar", "Lịch sự kiện tại các thành phố"),
    "demo_stats": L("Демо: синтетическая статистика", "Demo: synthetic statistics", "Demo: số liệu mô phỏng"),
    "demo_flights": L("Демо: синтетические прилёты", "Demo: synthetic arrivals", "Demo: chuyến bay mô phỏng"),
    "demo_news": L("Демо: примеры событий", "Demo: sample events", "Demo: sự kiện mẫu"),
    "demo_signals": L("Демо: сигналы рынков", "Demo: market signals", "Demo: tín hiệu thị trường"),
    "demo_market": L("Демо: прибытия по странам", "Demo: arrivals by country", "Demo: lượt khách theo quốc gia"),
}


def title(src_id: str, fallback: str) -> dict[str, str]:
    return TITLES.get(src_id) or TITLES.get(src_id.removesuffix("_ytd")) or {"ru": fallback, "en": fallback, "vi": fallback}


CATALOG: dict[str, dict] = {
    "nso_auto": dict(url="https://www.nso.gov.vn/", group="stats", license=OPEN_GOV,
                     freq=L("ежедневно 06:10, отчёт выходит ~6-го числа", "daily 06:10; the report is out around the 6th",
                            "hằng ngày lúc 06:10; báo cáo ra khoảng ngày 6 hằng tháng"),
                     gives=L("Ежемесячные международные прибытия по стране и по рынкам (Cục Thống kê, Минфин Вьетнама)",
                             "Monthly international arrivals for the country and by market (General Statistics Office)",
                             "Lượt khách quốc tế hằng tháng của cả nước và theo thị trường (Cục Thống kê, Bộ Tài chính)"),
                     feeds=L("история, сезонность, прогноз страны", "history, seasonality, country forecast",
                             "lịch sử, tính mùa vụ, dự báo cả nước")),
    "nso_annual": dict(url="https://pxweb.nso.gov.vn/pxweb/en/", group="stats", license=OPEN_GOV,
                       freq=L("отключён: NSO закрыл API", "off: NSO closed the API", "đã tắt: NSO đóng API"),
                       gives=L("Годовые прибытия по странам (база PX-Web)", "Annual arrivals by nationality (PX-Web database)",
                               "Lượt khách theo quốc tịch hằng năm (cơ sở dữ liệu PX-Web)"),
                       feeds=L("доли рынков, эластичности", "market shares, elasticities", "tỷ trọng thị trường, độ nhạy")),
    "province_auto": dict(url="https://baokhanhhoa.vn/du-lich", group="stats", license=L("цитирование прессы", "press citation", "trích dẫn báo chí"),
                          freq=L("каждые 6 часов", "every 6 hours", "mỗi 6 giờ"),
                          gives=L("Месячные цифры провинций из отчётов департаментов туризма в прессе",
                                  "Provincial monthly figures quoted from tourism department reports in the press",
                                  "Số liệu hằng tháng của các tỉnh, trích từ báo cáo của sở du lịch đăng trên báo"),
                          feeds=L("история и прогноз городов", "city history and forecasts", "lịch sử và dự báo theo thành phố")),
    "official_seed": dict(url="https://www.nso.gov.vn/", group="stats", license=OPEN_GOV,
                          freq=L("при установке", "at install", "khi cài đặt"),
                          gives=L("Проверенные вручную официальные цифры 2019–2026 со ссылками на публикации",
                                  "Hand-checked official figures 2019–2026 with links to publications",
                                  "Số liệu chính thức 2019–2026 đã đối chiếu thủ công, kèm đường dẫn nguồn"),
                          feeds=L("опорные точки калибровки", "calibration anchors", "mốc hiệu chỉnh")),
    "csv_upload": dict(url=None, group="stats", license=L("ваши данные", "your data", "dữ liệu của bạn"),
                       freq=L("вручную", "manual", "thủ công"),
                       gives=L("Цифры, загруженные владельцем (CSV по шаблону)", "Figures uploaded by the owner (CSV template)",
                               "Số liệu do chủ sở hữu tải lên (theo mẫu CSV)"),
                       feeds=L("история и прогноз", "history and forecast", "lịch sử và dự báo")),
    "gso": dict(url="https://www.gso.gov.vn/", group="stats", license=OPEN_GOV,
                freq=L("ежемесячно", "monthly", "hằng tháng"),
                gives=L("Исторические отчёты статистики (архив)", "Historical statistical reports (archive)", "Báo cáo thống kê các năm trước (lưu trữ)"),
                feeds=L("история", "history", "lịch sử")),
    "bvhttdl": dict(url="https://bvhttdl.gov.vn/", group="stats", license=OPEN_GOV,
                    freq=L("ежемесячно", "monthly", "hằng tháng"),
                    gives=L("Отчёты министерства культуры, спорта и туризма", "Ministry of Culture, Sports and Tourism reports",
                            "Báo cáo của Bộ Văn hóa, Thể thao và Du lịch"),
                    feeds=L("история", "history", "lịch sử")),
    "met_norway": dict(url="https://api.met.no/", group="signals", license=L("CC BY 4.0", "CC BY 4.0", "CC BY 4.0"),
                       freq=DAILY_0340,
                       gives=L("Прогноз погоды на 9 дней в городах Вьетнама и стран-источников", "9-day weather forecast in Vietnam and in source countries",
                               "Dự báo thời tiết 9 ngày tại các thành phố Việt Nam và các nước có khách"),
                       feeds=L("дождь в городе, холод дома", "rain at destination, cold at home", "mưa tại điểm đến, lạnh tại nước của khách")),
    "nasa_power": dict(url="https://power.larc.nasa.gov/", group="signals", license=L("открытые данные NASA", "NASA open data", "dữ liệu mở của NASA"),
                       freq=DAILY_0340,
                       gives=L("Фактическая температура и климатическая норма", "Observed temperature and climate normals",
                               "Nhiệt độ thực tế và mức trung bình khí hậu"),
                       feeds=L("аномалия температуры в стране гостя", "temperature anomaly in the guest's country",
                               "chênh lệch nhiệt độ so với bình thường tại nước của khách")),
    "cbr": dict(url="https://www.cbr.ru/currency_base/daily/", group="signals", license=L("открытые данные ЦБ РФ", "Bank of Russia open data", "dữ liệu mở của Ngân hàng Trung ương Nga"),
                freq=DAILY_0340,
                gives=L("Курсы рубля, воны, юаня, тенге, иены к донгу", "RUB, KRW, CNY, KZT, JPY rates vs the dong",
                        "Tỷ giá rúp, won, nhân dân tệ, tenge, yên so với đồng Việt Nam"),
                feeds=L("дешевле поездка — больше поездок", "cheaper trip → more trips", "chuyến đi rẻ hơn → nhiều chuyến đi hơn")),
    "wikipedia": dict(url="https://wikimedia.org/api/rest_v1/", group="signals",
                      license=L("CC0 (просмотры), CC BY-SA (тексты)", "CC0 (pageviews), CC BY-SA (text)", "CC0 (lượt xem), CC BY-SA (nội dung)"),
                      freq=L("ежедневно; маршруты по понедельникам", "daily; routes on Mondays", "hằng ngày; đường bay cập nhật thứ Hai"),
                      gives=L("Сколько людей в каждой стране читают о городе (на своём языке) и список авиамаршрутов аэропорта",
                              "How many people in each country read about the city in their language, and the airport's route list",
                              "Số người ở mỗi nước đọc về thành phố bằng tiếng của họ, và danh sách đường bay của sân bay"),
                      feeds=L("интерес к направлению (замена платных поисковых трендов)", "destination interest (free stand-in for search trends)",
                              "mức quan tâm điểm đến (thay thế miễn phí cho dữ liệu tìm kiếm)")),
    "gdelt": dict(url="https://www.gdeltproject.org/", group="signals", license=L("открытые данные", "open data", "dữ liệu mở"),
                  freq=DAILY_0340,
                  gives=L("Тон и объём публикаций о Вьетнаме в СМИ каждой страны", "Tone and volume of coverage of Vietnam in each country's media",
                          "Sắc thái và số lượng bài viết về Việt Nam trên báo chí từng nước"),
                  feeds=L("тон новостей", "news tone", "sắc thái tin tức")),
    "rss": dict(url="https://vnexpress.net/du-lich", group="news",
                license=L("заголовок + ссылка на оригинал", "headline + link to the original", "tiêu đề + đường dẫn tới bài gốc"),
                freq=L("каждые 30 минут", "every 30 minutes", "mỗi 30 phút"),
                gives=L("Новости о визах, рейсах, фестивалях, погоде; классифицируются правилами",
                        "News on visas, flights, festivals, weather; rule-based classification",
                        "Tin về thị thực, chuyến bay, lễ hội, thời tiết; phân loại theo quy tắc"),
                feeds=L("события и их влияние", "events and their impact", "sự kiện và mức ảnh hưởng")),
    "aerodatabox": dict(url="https://aerodatabox.com/", group="flights", license=L("бесплатный тариф, по желанию", "free tier, optional", "gói miễn phí, không bắt buộc"),
                        freq=L("2 раза в сутки в пределах лимита", "twice a day within the quota", "2 lần mỗi ngày trong giới hạn miễn phí"),
                        gives=L("Прилёты по аэропортам и странам вылета", "Arrivals by airport and origin country",
                                "Chuyến bay đến theo sân bay và nước khởi hành"),
                        feeds=L("прилёты, доли рынков", "arrivals, market shares", "lượt bay đến, tỷ trọng thị trường")),
    "holidays": dict(url="https://en.wikipedia.org/wiki/Public_holidays_in_Vietnam", group="holidays", license=L("справочник", "reference", "tài liệu tham khảo"),
                     freq=L("при установке", "at install", "khi cài đặt"),
                     gives=L("Праздники Вьетнама и стран-источников, местные фестивали", "Holidays in Vietnam and source countries, local festivals",
                             "Ngày lễ của Việt Nam và các nước có khách, lễ hội địa phương"),
                     feeds=L("календарные эффекты", "calendar effects", "ảnh hưởng của lịch lễ")),
    "events_calendar": dict(url=None, group="holidays", license=L("справочник + новости", "reference + news", "tài liệu tham khảo + tin tức"),
                            freq=L("ежедневно 03:40", "daily 03:40", "hằng ngày lúc 03:40"),
                            gives=L("Фестивали, праздники, спортивные и культурные события в городах: даты, значимость, ожидаемый наплыв",
                                    "Festivals, holidays, sports and cultural events in each city: dates, significance, expected inflow",
                                    "Lễ hội, ngày lễ, sự kiện thể thao và văn hóa tại từng thành phố: thời gian, mức độ quan trọng, lượng khách tăng thêm dự kiến"),
                            feeds=L("блок «События и наплыв»", "the «Events and inflow» block", "mục «Sự kiện và lượng khách tăng thêm»")),
}
DEMO = dict(url=None, group=None, license=L("синтетические", "synthetic", "mô phỏng"), freq=L("—", "—", "—"),
            gives=L("Заглушка, пока реальный источник не подключён; помечена на сайте",
                    "Placeholder until the real source is connected; labelled on the site",
                    "Dữ liệu tạm thời cho đến khi kết nối nguồn thật; có gắn nhãn trên trang"),
            feeds=L("—", "—", "—"))

FEED_NAMES = {"vnexpress": "VnExpress — Du lịch", "tuoitre": "Tuổi Trẻ — Du lịch", "vietnamplus": "VietnamPlus — Du lịch",
              "ator": "АТОР (Россия)", "yonhap_en": "Yonhap (Корея)", "baokhanhhoa": "Báo Khánh Hòa — Du lịch",
              "vnexpress_dulich": "VnExpress — Du lịch", "vneconomy_dulich": "VnEconomy — Du lịch"}


def describe(src_id: str) -> dict:
    base = CATALOG.get(src_id) or CATALOG.get(src_id.removesuffix("_ytd")) or (DEMO if src_id.startswith("demo") else {})
    return {"title": TITLES.get(src_id) or TITLES.get(src_id.removesuffix("_ytd")),
            **{k: base.get(k) for k in ("url", "license", "freq", "gives", "feeds")}}


DISABLED_TEXT = {"nso_annual": L("NSO закрыл PX-Web API; годовые цифры по странам идут из ежемесячных отчётов",
                                 "NSO closed the PX-Web API; annual figures by country come from the monthly reports",
                                 "NSO đã đóng API PX-Web; số liệu theo quốc gia hằng năm lấy từ báo cáo hằng tháng")}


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
        off = DISABLED_TEXT.get(s.id, L(DISABLED[s.id], DISABLED[s.id], DISABLED[s.id])) if s.id in DISABLED else None
        err = not off and bool(s.last_error_at and (not s.last_success_at or s.last_error_at > s.last_success_at))
        rows.append({"id": s.id, "name": s.name, "kind": s.kind, "demo": s.is_demo, **describe(s.id), "disabled": off,
                     "group": (CATALOG.get(s.id) or {}).get("group") or s.kind,
                     "updated_at": s.last_success_at.isoformat() + "Z" if s.last_success_at else None,
                     "error": err, "connected": bool(s.last_success_at) or s.is_demo})
    cities = {c.id: {"iata": c.iata, "name": {"ru": c.name_ru, "en": c.name_en, "vi": c.name_vi}} for c in db.scalars(select(City))}
    since = datetime.utcnow() - timedelta(days=days)
    news = [{"id": n.id, "date": n.published_at.strftime("%Y-%m-%d"), "type": n.event_type, "impact": n.impact_score,
             "title": {"ru": n.title_ru, "en": n.title_en, "vi": n.title_en}, "summary": {"ru": n.summary_ru, "en": n.summary_en, "vi": n.summary_en},
             "url": n.source_url, "source": n.source_name, "demo": n.source_id.startswith("demo_"), "market": n.market,
             "city": cities.get(n.city_id)}
            for n in db.scalars(select(NewsEvent).where(NewsEvent.published_at >= since).order_by(NewsEvent.published_at.desc()).limit(300))]
    return {"generated_at": datetime.utcnow().isoformat() + "Z", "groups": GROUPS, "sources": rows, "feeds": feeds(), "news": news}
