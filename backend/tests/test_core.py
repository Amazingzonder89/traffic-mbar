from app.ingest.aerodatabox import aggregate
from app.nlg.templates import summary


def test_aerodatabox_aggregate():
    payload = {"arrivals": [
        {"movement": {"scheduledTime": {"local": "2026-12-06 10:35+07:00"}, "airport": {"countryCode": "KR"}},
         "airline": {"iata": "VJ"}},
        {"movement": {"scheduledTime": {"local": "2026-12-06 10:50+07:00"}, "airport": {"countryCode": "KR"}},
         "airline": {"iata": "VJ"}},
    ]}
    c = aggregate(payload)
    assert sum(c.values()) == 2 and list(c)[0][1] == "KR"


def test_template_has_no_invented_numbers():
    t = summary({"ru": "Нячанг", "en": "Nha Trang"}, 30, 182000, 9.4, None, [], False, "ru")
    assert "182" in t and "+9%" in t


def test_signal_parsers():
    from app.ingest.signals_live import parse_cbr, parse_gdelt_timeline, vnd_per_unit
    xml = ('<?xml version="1.0" encoding="windows-1251"?><ValCurs Date="07.12.2026" name="Foreign Currency Market">'
           '<Valute ID="R01815"><NumCode>410</NumCode><CharCode>KRW</CharCode><Nominal>1000</Nominal><Name>x</Name><Value>55,1234</Value></Valute>'
           '<Valute ID="R01150"><NumCode>704</NumCode><CharCode>VND</CharCode><Nominal>10000</Nominal><Name>y</Name><Value>30,0000</Value></Valute>'
           '<Valute ID="R01235"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal><Name>z</Name><Value>80,0000</Value></Valute>'
           '</ValCurs>')
    r = parse_cbr(xml)
    assert abs(r["VND"] - 0.003) < 1e-9
    v = vnd_per_unit(r)
    assert abs(v["RU"] - 1 / 0.003) < 1e-6 and abs(v["KR"] - 0.0551234 / 0.003) < 1e-6
    g = parse_gdelt_timeline({"timeline": [{"series": "Average Tone", "data": [{"date": "20261201T000000Z", "value": -1.5}]}]})
    assert g[0][1] == -1.5


def test_nso_parser():
    from app.ingest.stats_csv import parse_nso_total
    d, v = parse_nso_total("Khách quốc tế đến nước ta tháng 11/2026 ước đạt 2,02 triệu lượt người, tăng 9%")
    assert d.month == 11 and d.year == 2026 and v == 2020000


WT = '==Airlines and destinations==\n===Passenger===\n{| class="wikitable"\n! Airlines !! Destinations\n|-\n| [[Korean Air]] || [[Incheon International Airport|Seoul–Incheon]]\n|-\n| [[Aeroflot]]\n| [[Sheremetyevo International Airport|Moscow–Sheremetyevo]]\n|-\n| [[VietJet Air]]\n| [[Busan]], [[Daegu]], [[Almaty]], \'\'\'Seasonal charter:\'\'\' [[Novosibirsk]]\n|}\n===Cargo===\n| [[X]] | [[Shanghai]]\n'


def test_free_source_parsers():
    from app.ingest.signals_live import parse_met_daily, parse_pageviews, parse_power_daily, parse_routes
    pv = parse_pageviews({"items": [{"project": "ru.wikipedia", "article": "Нячанг", "granularity": "daily",
                                     "timestamp": "2026120100", "agent": "user", "views": 1234}]})
    assert pv[0][1] == 1234.0 and pv[0][0].day == 1
    pw = parse_power_daily({"properties": {"parameter": {"T2M": {"20261201": -5.2, "20261202": -999.0}}}})
    assert len(pw) == 1 and pw[0][1] == -5.2
    met = parse_met_daily({"properties": {"timeseries": [
        {"time": "2026-12-08T00:00:00Z", "data": {"instant": {"details": {"air_temperature": -4.0}},
                                                   "next_1_hours": {"details": {"precipitation_amount": 0.5}}}},
        {"time": "2026-12-08T01:00:00Z", "data": {"instant": {"details": {"air_temperature": -6.0}},
                                                   "next_1_hours": {"details": {"precipitation_amount": 1.0}}}}]}})
    d = list(met.values())[0]
    assert d["temp"] == -5.0 and d["precip"] == 1.5
    r = parse_routes(WT)
    assert r["KR"] == 3 and r["RU"] == 2 and r["KZ"] == 1 and r["CN"] == 0, r


def test_news_classifier():
    from app.nlg.classify import classify
    c = classify("Vietjet mở đường bay thẳng Almaty – Nha Trang từ tháng 12", "Hãng bay thêm chuyến bay mới cho du khách Kazakhstan.")
    assert c.city == "CXR" and c.market == "KZ" and c.event_type == "flights" and c.impact > 0, c
    c = classify("Bão số 13 đổ bộ Khánh Hòa, hủy nhiều chuyến bay", "Du lịch bị ảnh hưởng.")
    assert c.event_type == "weather" and c.impact < 0 and c.half_life_days == 5, c
    assert classify("Giá vàng hôm nay", "Thị trường vàng") is None


def test_official_parsers():
    from app.ingest.official import parse_nso_report, parse_province_news, vi_number
    assert vi_number("2,02", "triệu") == 2_020_000 and vi_number("640.000", None) == 640_000 and vi_number("864", "nghìn") == 864_000
    txt = ("<p>Khách quốc tế đến nước ta tháng 11/2026 ước đạt 2,02 triệu lượt người, tăng 8,9% so với tháng trước.</p>"
           "<p>Tính chung 11 tháng năm 2026, khách đến từ Trung Quốc đạt 4,82 triệu lượt người; Hàn Quốc đạt 3,65 triệu lượt; "
           "Liên bang Nga đạt 1,37 triệu lượt.</p>")
    f = parse_nso_report(txt)
    tot = [x for x in f if x.metric == "international"]
    assert tot and tot[0].value == 2_020_000 and tot[0].period.month == 11
    ytd = {x.market: x.value for x in f if x.metric == "market_ytd"}
    assert ytd == {"CN": 4_820_000, "KR": 3_650_000, "RU": 1_370_000}, ytd
    p = parse_province_news("Ngày 1/12, Sở Văn hóa, Thể thao và Du lịch Khánh Hòa cho biết, trong tháng 11/2026, tổng lượt khách du lịch "
                            "đến tỉnh ước đạt hơn 1 triệu lượt, tăng 56,9%. Trong đó, khách quốc tế đạt hơn 640.000 lượt, tăng 63,1%.")
    got = {x.metric: x.value for x in p}
    assert got.get("international") == 640_000, p
    p2 = parse_province_news("Trong tháng 11/2026, Khánh Hòa: tổng lượt khách du lịch đến tỉnh ước đạt hơn 1 triệu lượt, khách quốc tế đạt hơn 640.000 lượt.")
    got2 = {x.metric: x.value for x in p2}
    assert got2 == {"international": 640_000, "total": 1_000_000}, p2


def test_official_real_phrasings():
    from datetime import date
    from app.ingest.official import parse_nso_report
    cases = [
        ("Trong tháng 8/2026, khách quốc tế đến Việt Nam ước đạt 1,99 triệu lượt người, tăng 19,7% so với tháng trước.", date(2026, 9, 3), (2026, 8, 1_990_000)),
        ("Tháng 11/2023, khách quốc tế đến Việt Nam đạt hơn 1,2 triệu lượt khách, tăng gần 11% so với tháng trước.", date(2023, 12, 3), (2023, 11, 1_200_000)),
        ("Theo số liệu từ Cục Thống kê, trong tháng 11, khách quốc tế đến Việt Nam đạt gần 1,98 triệu lượt, tăng 14%.", date(2025, 12, 6), (2025, 11, 1_980_000)),
    ]
    for text, pub, (y, m, v) in cases:
        f = [x for x in parse_nso_report(text, "", pub) if x.metric == "international"]
        assert f and (f[0].period.year, f[0].period.month, f[0].value) == (y, m, v), (text, f)


def test_sources_catalog_has_links():
    from app import catalog
    from app.db import SessionLocal

    with SessionLocal() as db:
        p = catalog.sources_page(db)
    real = [s for s in p["sources"] if not s["demo"] and s["id"] != "csv_upload"]
    assert real and all(s["url"] for s in real)
    assert all(f["url"].startswith("https://") for f in p["feeds"])
    assert not any(s["id"].endswith("_ytd") for s in p["sources"])


def test_every_destination_has_a_fallback_title():
    """A missing fallback title used to crash the whole Wikipedia job (None.replace)."""
    from app.ingest.markets import DEST_EN_TITLE, MARKETS, SEARCH_TERMS

    for lang in {c["search"] for c in MARKETS.values()}:
        missing = [i for i in DEST_EN_TITLE if not SEARCH_TERMS.get(lang, {}).get(i)]
        assert not missing, f"{lang}: no article title for {missing}"


def test_rate_limited_source_is_busy_not_dead():
    """429 / 503 must be «try again later» (SourceBusy), not a permanent failure."""
    from app.ingest.http import SourceBusy, SourceDown

    assert issubclass(SourceBusy, SourceDown)
