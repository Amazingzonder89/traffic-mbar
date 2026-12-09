"""Static reference data: cities/airports, sources, Vietnamese holiday calendar.

Adding a city = one entry here (or a row in `city`) + nothing else (ТЗ §9 масштабируемость).
"""
from datetime import date, timedelta

CITIES = [
    # iata, icao, ru, en, vi, province, lat, lon, tier, poll_hours
    ("SGN", "VVTS", "Хошимин", "Ho Chi Minh City", "TP. Hồ Chí Minh", "Hồ Chí Minh", 10.776, 106.700, "full", 4),
    ("HAN", "VVNB", "Ханой", "Hanoi", "Hà Nội", "Hà Nội", 21.028, 105.854, "full", 4),
    ("DAD", "VVDN", "Дананг", "Da Nang", "Đà Nẵng", "Đà Nẵng", 16.054, 108.202, "full", 6),
    ("CXR", "VVCR", "Нячанг", "Nha Trang", "Nha Trang", "Khánh Hòa", 12.238, 109.196, "full", 6),
    ("PQC", "VVPQ", "Фукуок", "Phu Quoc", "Phú Quốc", "Kiên Giang", 10.227, 103.967, "full", 6),
    ("HUI", "VVPB", "Хюэ", "Hue", "Huế", "Thừa Thiên Huế", 16.463, 107.590, "partial", 24),
    ("DLI", "VVDL", "Далат", "Da Lat", "Đà Lạt", "Lâm Đồng", 11.940, 108.458, "partial", 24),
    ("HPH", "VVCI", "Хайфон", "Hai Phong", "Hải Phòng", "Hải Phòng", 20.844, 106.688, "partial", 24),
    ("VDO", "VVVD", "Халонг", "Ha Long", "Hạ Long", "Quảng Ninh", 20.951, 107.080, "partial", 24),
    ("UIH", "VVPC", "Куинён", "Quy Nhon", "Quy Nhơn", "Bình Định", 13.782, 109.219, "partial", 24),
]

SOURCES = [
    ("gso", "GSO / Cục Thống kê", "stats"),
    ("bvhttdl", "Портал открытых данных BVHTTDL", "stats"),
    ("aerodatabox", "AeroDataBox (бесплатный тариф)", "flights"),
    ("rss", "RSS: VietnamPlus, VnExpress, Tuổi Trẻ", "news"),
    ("holidays", "Календарь праздников Вьетнама", "holidays"),
    ("demo_stats", "Демо: синтетическая статистика", "stats"),
    ("demo_flights", "Демо: синтетические прилёты", "flights"),
    ("demo_news", "Демо: примеры событий", "news"),
    ("met_norway", "MET Norway: прогноз погоды (CC BY 4.0)", "signals"),
    ("nasa_power", "NASA POWER: фактическая погода и нормы", "signals"),
    ("cbr", "Банк России: курсы валют к донгу", "signals"),
    ("wikipedia", "Википедия: интерес к направлениям и маршруты аэропортов", "signals"),
    ("gdelt", "GDELT: тон новостей о Вьетнаме", "signals"),
    ("nso_auto", "Cục Thống kê: ежемесячные отчёты (автосбор)", "stats"),
    ("nso_annual", "Cục Thống kê PX-Web: годовые прибытия по странам", "stats"),
    ("province_auto", "Провинции: ежемесячные данные из прессы (автосбор)", "stats"),
    ("official_seed", "Официальные данные 2025–2026 (проверенные публикации)", "stats"),
    ("csv_upload", "Загрузка статистики (CSV)", "stats"),
    ("demo_signals", "Демо: сигналы рынков", "signals"),
    ("demo_market", "Демо: прибытия по странам", "stats"),
]

# Sources switched off on purpose: not collected, shown as «выкл» instead of «ОШИБКА».
# pxweb.nso.gov.vn/pxweb/api/* redirects to ErrorGeneral.aspx since Dec 2026 — the API is gone.
# Annual by-country numbers still come from the monthly NSO reports (nso_auto).
DISABLED = {"nso_annual": "NSO закрыл PX-Web API; годовые цифры по странам идут из ежемесячных отчётов"}

# Lunar holidays, Gregorian dates (verified calendar).
TET = {2019: "2019-02-05", 2020: "2020-01-25", 2021: "2021-02-12", 2022: "2022-02-01", 2023: "2023-01-22",
       2024: "2024-02-10", 2025: "2025-01-29", 2026: "2026-02-17", 2027: "2027-02-06", 2028: "2028-01-26"}
HUNG_KINGS = {2019: "2019-04-14", 2020: "2020-04-02", 2021: "2021-04-21", 2022: "2022-04-10",
              2023: "2023-04-29", 2024: "2024-04-18", 2025: "2025-04-07", 2026: "2026-04-26",
              2027: "2027-04-16", 2028: "2028-04-04"}


def holidays(years=range(2019, 2029)):
    """Yield dicts for the `holiday` table. Windows feed Prophet's holiday effects."""
    for y in years:
        if y in TET:
            yield dict(day=date.fromisoformat(TET[y]), key="tet", name_ru="Тет (Новый год по лунному календарю)",
                       name_en="Tết (Lunar New Year)", lower_window=-7, upper_window=7)
        if y in HUNG_KINGS:
            yield dict(day=date.fromisoformat(HUNG_KINGS[y]), key="hung_kings", name_ru="День королей Хунгов",
                       name_en="Hùng Kings' Day", lower_window=-1, upper_window=1)
        yield dict(day=date(y, 1, 1), key="new_year", name_ru="Новый год", name_en="New Year",
                   lower_window=-2, upper_window=1)
        yield dict(day=date(y, 4, 30), key="reunification", name_ru="30/4–1/5: длинные выходные",
                   name_en="30/4–1/5 long weekend", lower_window=-2, upper_window=3)
        yield dict(day=date(y, 9, 2), key="national_day", name_ru="День независимости (2/9)",
                   name_en="National Day (2/9)", lower_window=-2, upper_window=1)
        yield dict(day=date(y, 12, 25), key="xmas", name_ru="Рождество и сезон праздников",
                   name_en="Christmas season", lower_window=-3, upper_window=6)


# Local festivals (approximate fixed windows; refined by news enrichment in stage 2).
LOCAL_FESTIVALS = {
    "DAD": [((6, 7), "local_diff", "Фестиваль фейерверков в Дананге (DIFF)", "Da Nang Fireworks Festival", 0, 30)],
    "CXR": [((6, 10), "local_sea", "Морской фестиваль Нячанга", "Nha Trang Sea Festival", -1, 3)],
    "HUI": [((6, 1), "local_hue", "Фестиваль Хюэ", "Hue Festival", 0, 6)],
    "DLI": [((12, 15), "local_flower", "Фестиваль цветов Далата", "Da Lat Flower Festival", -2, 5)],
}


def local_festivals(years=range(2019, 2029)):
    for iata, items in LOCAL_FESTIVALS.items():
        for y in years:
            for (m, d), key, ru, en, lw, uw in items:
                yield iata, dict(day=date(y, m, d), key=key, name_ru=ru, name_en=en, lower_window=lw, upper_window=uw)


def daterange(a: date, b: date):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


COUNTRY_NAMES = {  # code: (ru, en, vi)
    "VN": ("Вьетнам (внутренние)", "Vietnam (domestic)", "Việt Nam (nội địa)"), "CN": ("Китай", "China", "Trung Quốc"),
    "KR": ("Южная Корея", "South Korea", "Hàn Quốc"), "RU": ("Россия", "Russia", "Nga"), "KZ": ("Казахстан", "Kazakhstan", "Kazakhstan"),
    "JP": ("Япония", "Japan", "Nhật Bản"), "TW": ("Тайвань", "Taiwan", "Đài Loan"), "TH": ("Таиланд", "Thailand", "Thái Lan"),
    "SG": ("Сингапур", "Singapore", "Singapore"), "MY": ("Малайзия", "Malaysia", "Malaysia"), "IN": ("Индия", "India", "Ấn Độ"),
    "US": ("США", "USA", "Hoa Kỳ"), "AU": ("Австралия", "Australia", "Úc"), "HK": ("Гонконг", "Hong Kong", "Hồng Kông"),
    "QA": ("Катар", "Qatar", "Qatar"), "AE": ("ОАЭ", "UAE", "UAE"), "FR": ("Франция", "France", "Pháp"),
    "DE": ("Германия", "Germany", "Đức"), "KH": ("Камбоджа", "Cambodia", "Campuchia"), "PH": ("Филиппины", "Philippines", "Philippines"),
}


def country_name(code: str) -> dict[str, str]:
    ru, en, vi = COUNTRY_NAMES.get(code, (code, code, code))
    return {"ru": ru, "en": en, "vi": vi}


# Vietnamese names of the holiday keys stored in the `holiday` table (ru/en live in the table itself).
HOLIDAY_VI = {
    "tet": "Tết Nguyên đán", "hung_kings": "Giỗ Tổ Hùng Vương", "new_year": "Tết Dương lịch",
    "reunification": "Kỳ nghỉ 30/4–1/5", "national_day": "Quốc khánh 2/9", "xmas": "Giáng sinh và mùa lễ hội cuối năm",
    "local_diff": "Lễ hội Pháo hoa Quốc tế Đà Nẵng (DIFF)", "local_sea": "Festival Biển Nha Trang",
    "local_hue": "Festival Huế", "local_flower": "Festival Hoa Đà Lạt",
}
