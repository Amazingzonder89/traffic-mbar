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
