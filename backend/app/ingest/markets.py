"""Source markets: where tourists come from, and the signals that move each market.

For every market we track:
* weather at home (cold / grey weather pushes demand for a warm beach),
* search interest in each Vietnamese destination (Yandex Wordstat for RU/KZ, Naver for KR),
* the home currency vs VND (cheaper trip → more trips),
* news tone and volume about Vietnam in that country's media + classified political/visa events,
* home holidays (peaks: RU New Year & May, KR Seollal & Chuseok, CN Golden Week),
* scheduled flights from that country (AeroDataBox, when connected).
"""
from datetime import date

MARKETS = {
    # code: ru, en, currency, weather points (name, lat, lon, weight), search engine, flight origin codes
    "RU": dict(ru_gen="России", ru="Россия", en="Russia", ccy="RUB", wx=[("Москва", 55.75, 37.62, .45), ("Екатеринбург", 56.84, 60.61, .2),
               ("Новосибирск", 55.03, 82.92, .2), ("Владивосток", 43.12, 131.89, .15)], search="wordstat", origins=["RU"]),
    "KR": dict(ru_gen="Южной Кореи", ru="Южная Корея", en="South Korea", ccy="KRW", wx=[("Сеул", 37.57, 126.98, .75), ("Пусан", 35.18, 129.08, .25)],
               search="naver", origins=["KR"]),
    "CN": dict(ru_gen="Китая", ru="Китай", en="China", ccy="CNY", wx=[("Пекин", 39.90, 116.40, .35), ("Шанхай", 31.23, 121.47, .35), ("Гуанчжоу", 23.13, 113.26, .3)],
               search=None, origins=["CN", "HK"]),
    "KZ": dict(ru_gen="Казахстана", ru="Казахстан", en="Kazakhstan", ccy="KZT", wx=[("Алматы", 43.24, 76.89, .6), ("Астана", 51.17, 71.43, .4)],
               search="wordstat", origins=["KZ"]),
    "JP": dict(ru_gen="Японии", ru="Япония", en="Japan", ccy="JPY", wx=[("Токио", 35.68, 139.69, .7), ("Осака", 34.69, 135.50, .3)], search=None, origins=["JP"]),
    "TW": dict(ru_gen="Тайваня", ru="Тайвань", en="Taiwan", ccy="TWD", wx=[("Тайбэй", 25.03, 121.57, 1.0)], search=None, origins=["TW"]),
}

# Search phrases per destination, per engine (native language — that's what people type)
SEARCH_TERMS = {
    "wordstat": {"CXR": "нячанг", "PQC": "фукуок", "DAD": "дананг", "SGN": "хошимин", "HAN": "ханой", "VN": "вьетнам отдых"},
    "naver": {"CXR": "나트랑", "PQC": "푸꾸옥", "DAD": "다낭", "SGN": "호치민", "HAN": "하노이", "VN": "베트남 여행"},
}

# Home holidays that create outbound peaks (start, end) — lunar dates verified for 2025–2027
ORIGIN_HOLIDAYS = {
    "RU": lambda y: [(date(y, 1, 1), date(y, 1, 8)), (date(y, 5, 1), date(y, 5, 11))],
    "KR": lambda y: [{2025: (date(2025, 1, 27), date(2025, 1, 31)), 2026: (date(2026, 2, 15), date(2026, 2, 18)),
                      2027: (date(2027, 2, 5), date(2027, 2, 9))}.get(y, (date(y, 2, 1), date(y, 2, 1))),
                     {2025: (date(2025, 10, 3), date(2025, 10, 9)), 2026: (date(2026, 9, 24), date(2026, 9, 27)),
                      2027: (date(2027, 9, 14), date(2027, 9, 16))}.get(y, (date(y, 9, 20), date(y, 9, 20)))],
    "CN": lambda y: [(date(y, 10, 1), date(y, 10, 7))],
    "KZ": lambda y: [(date(y, 3, 21), date(y, 3, 25)), (date(y, 1, 1), date(y, 1, 2))],
    "JP": lambda y: [(date(y, 4, 29), date(y, 5, 5)), (date(y, 12, 28), date(y, 12, 31))],
    "TW": lambda y: [(date(y, 10, 10), date(y, 10, 10))],
}

# GDELT queries: Vietnam coverage in the market's own media (sourcecountry uses FIPS codes)
GDELT_SOURCE = {"RU": "RS", "KR": "KS", "CN": "CH", "KZ": "KZ", "JP": "JA", "TW": "TW"}

# Official provincial shares we already know (source noted). CSV upload can add more.
OFFICIAL_SHARES = [
    # Sở VHTTDL Khánh Hòa, 6 months 2026: KR ≈ 40%, Russia+CIS ≈ 24%, China ≈ 12% of international arrivals
    ("CXR", date(2026, 6, 1), {"KR": .40, "RU": .19, "KZ": .05, "CN": .12},
     "Sở VHTTDL Khánh Hòa, 6 мес. 2026 (РФ+СНГ 24% разделено РФ/КЗ по рейсам)"),
]
