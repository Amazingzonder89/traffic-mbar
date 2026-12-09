"""Events engine: lunar calendar against official dates, date parsing from news, block shape."""
from datetime import date

from app.events import lunar
from app.events.catalog import EVENTS, MARKET_HOLIDAYS
from app.events.engine import _expand, city_events, dates_in_text
from app.i18n import LANGS
from app.ingest.reference import HUNG_KINGS, TET


def test_lunar_matches_official_tet_and_hung_kings():
    for y, d in TET.items():
        assert lunar.to_solar(1, 1, y).isoformat() == d
    for y, d in HUNG_KINGS.items():
        assert lunar.to_solar(10, 3, y).isoformat() == d
    # official Tết 2027 holiday: 28 Chạp (4/2) … mùng 5 (10/2)
    assert lunar.to_solar(28, 12, 2026) == date(2027, 2, 4)
    assert lunar.to_solar(5, 1, 2027) == date(2027, 2, 10)
    assert lunar.to_lunar(date(2027, 2, 6))[:2] == (1, 1)


def test_every_event_has_three_languages_and_valid_dates():
    for ev in EVENTS + MARKET_HOLIDAYS:
        for field in ("name", "about"):
            assert set(ev[field]) == set(LANGS) and all(ev[field].values()), ev["key"]
    for ev in EVENTS:
        for a, b, conf, _ in _expand(ev, date(2026, 12, 1), date(2027, 12, 31)):
            assert a <= b and conf in ("confirmed", "estimated"), ev["key"]


def test_dates_in_vietnamese_news():
    pub = date(2026, 12, 5)
    assert dates_in_text("Festival diễn ra từ 19 - 31/12", pub) == (date(2026, 12, 19), date(2026, 12, 31))
    assert dates_in_text("từ ngày 30/12/2026 đến 3/1/2027", pub) == (date(2026, 12, 30), date(2027, 1, 3))
    assert dates_in_text("ngày 20/1 sẽ khai mạc", pub) == (date(2027, 1, 20), date(2027, 1, 20))
    assert dates_in_text("không có ngày", pub) is None


def test_city_events_block_without_forecast():
    payload = {"history": {"monthly": [{"period": f"2026-{m:02d}", "total": 300_000, "international": 150_000} for m in range(1, 13)]}}
    block = city_events("DLI", date(2026, 12, 9), payload, [{"code": "KR", "mix_pct": 40.0, "name": {l: "KR" for l in LANGS}}], [])
    keys = [x["key"] for x in block["items"]]
    assert "dli_flower" in keys and "tet" in keys and "kr_seollal" in keys
    flower = next(x for x in block["items"] if x["key"] == "dli_flower")
    assert flower["level"] == "very_high" and not flower["in_forecast"] and flower["inflow"]["extra"] > 0
    assert set(block["by_horizon"]) == {"7", "30", "90"}
