from app.ingest.aerodatabox import aggregate
from app.nlg.claude import numbers_ok
from app.nlg.templates import summary


def test_llm_number_guard():
    inp = '{"point": 182000, "yoy": 9.4}'
    assert numbers_ok("Ожидается 182 000 прибытий, +9.4%", inp)
    assert not numbers_ok("Ожидается 200 000 прибытий", inp)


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
    from app.ingest.signals_live import parse_cbr, parse_gdelt_timeline, parse_naver, parse_wordstat, vnd_per_unit
    xml = ('<?xml version="1.0" encoding="windows-1251"?><ValCurs Date="07.12.2026" name="Foreign Currency Market">'
           '<Valute ID="R01815"><NumCode>410</NumCode><CharCode>KRW</CharCode><Nominal>1000</Nominal><Name>x</Name><Value>55,1234</Value></Valute>'
           '<Valute ID="R01150"><NumCode>704</NumCode><CharCode>VND</CharCode><Nominal>10000</Nominal><Name>y</Name><Value>30,0000</Value></Valute>'
           '<Valute ID="R01235"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal><Name>z</Name><Value>80,0000</Value></Valute>'
           '</ValCurs>')
    r = parse_cbr(xml)
    assert abs(r["VND"] - 0.003) < 1e-9
    v = vnd_per_unit(r)
    assert abs(v["RU"] - 1 / 0.003) < 1e-6 and abs(v["KR"] - 0.0551234 / 0.003) < 1e-6
    assert parse_wordstat({"results": [{"date": "2025-12-01T00:00:00Z", "count": "1999", "share": 0.002}]})[0][1] == 1999.0
    n = parse_naver({"results": [{"title": "CXR", "keywords": ["나트랑"], "data": [{"period": "2026-11-01", "ratio": 70.1}]}]})
    assert n["CXR"][0][1] == 70.1
    g = parse_gdelt_timeline({"timeline": [{"series": "Average Tone", "data": [{"date": "20261201T000000Z", "value": -1.5}]}]})
    assert g[0][1] == -1.5


def test_nso_parser():
    from app.ingest.stats_csv import parse_nso_total
    d, v = parse_nso_total("Khách quốc tế đến nước ta tháng 11/2026 ước đạt 2,02 triệu lượt người, tăng 9%")
    assert d.month == 11 and d.year == 2026 and v == 2020000
