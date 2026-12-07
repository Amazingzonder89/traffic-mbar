"""Rule-based news classifier — replaces a paid LLM. Deterministic, explainable, microseconds per item.

For each RSS item: which city, which origin market, which event type, signed impact (−1..1) and how
long the effect lasts. Lexicons cover Vietnamese, Russian and English (the languages of our feeds).
Summaries are the feed's own lead sentence (trimmed), so no text is invented. Items that match no
tourism lexicon are dropped. Precision over recall: an unclear item gets impact 0 and is shown only
in the news feed, never in the forecast.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

CITY_WORDS = {
    "CXR": ["nha trang", "khánh hòa", "khanh hoa", "cam ranh", "нячанг", "камрань"],
    "PQC": ["phú quốc", "phu quoc", "фукуок"],
    "DAD": ["đà nẵng", "da nang", "дананг", "hội an", "hoi an"],
    "SGN": ["tp.hcm", "tp hcm", "hồ chí minh", "ho chi minh", "sài gòn", "saigon", "хошимин", "tân sơn nhất"],
    "HAN": ["hà nội", "hanoi", "ha noi", "ханой", "nội bài"],
    "HUI": ["huế", "hue city", "хюэ"], "DLI": ["đà lạt", "da lat", "далат"], "HPH": ["hải phòng", "hai phong", "хайфон"],
    "VDO": ["hạ long", "ha long", "quảng ninh", "халонг"], "UIH": ["quy nhơn", "quy nhon", "bình định", "куинён"],
}
MARKET_WORDS = {
    "RU": ["nga", "người nga", "russia", "russian", "росси", "российск", "русск", "аэрофлот", "aeroflot", "москв", "новосиб", "сибир"],
    "KR": ["hàn quốc", "korea", "korean", "корея", "корей", "seoul", "сеул", "busan", "incheon", "t'way", "jeju air", "jin air"],
    "CN": ["trung quốc", "china", "chinese", "кита", "bắc kinh", "thượng hải", "beijing", "shanghai", "guangzhou"],
    "KZ": ["kazakhstan", "казахстан", "almaty", "алматы", "air astana", "scat"],
    "JP": ["nhật bản", "japan", "japanese", "япони", "tokyo", "токио"],
    "TW": ["đài loan", "taiwan", "тайвань", "taipei"],
}
TYPE_WORDS = {
    "visa": ["visa", "thị thực", "miễn thị thực", "e-visa", "виза", "безвиз", "въезд"],
    "flights": ["đường bay", "chuyến bay", "hãng bay", "charter", "чартер", "рейс", "авиакомпан", "flight", "route", "airline"],
    "weather": ["bão", "áp thấp", "mưa lớn", "lũ", "storm", "typhoon", "flood", "тайфун", "шторм", "ливн", "наводн"],
    "festival": ["lễ hội", "festival", "фестиваль", "pháo hoa", "fireworks", "фейерверк", "carnival", "marathon"],
    "politics": ["trừng phạt", "sanction", "санкци", "cảnh báo du lịch", "travel advisory", "ngoại giao", "diplomat",
                 "дипломат", "отношени", "запрет", "ban ", "thanh toán", "payment", "оплат", "mir", "мир карт"],
    "macro": ["tỷ giá", "exchange rate", "курс", "lạm phát", "inflation", "giá vé", "ticket price", "цены на"],
}
POS = ["mở", "khai trương", "thêm", "tăng", "miễn", "nối lại", "new", "launch", "resume", "add", "increase", "extend",
       "открыва", "запуска", "возобнов", "нов", "рост", "увелич", "продл", "отмен виз", "упрощ"]
NEG = ["hủy", "tạm dừng", "dừng", "giảm", "đóng cửa", "cancel", "suspend", "halt", "drop", "decline", "ban", "warning",
       "отмен", "приостан", "закры", "сниж", "паден", "запрет", "предупрежд", "bão", "storm", "typhoon", "тайфун", "санкци"]
HALF_LIFE = {"weather": 5, "festival": 10, "flights": 45, "visa": 60, "politics": 30, "macro": 30}
BASE_IMPACT = {"weather": 0.5, "festival": 0.3, "flights": 0.5, "visa": 0.7, "politics": 0.5, "macro": 0.3}
TOURISM = ["du lịch", "du khách", "khách quốc tế", "tourism", "tourist", "travel", "турист", "туризм", "отдых"] + \
          [w for ws in TYPE_WORDS.values() for w in ws]


@dataclass
class Classified:
    city: str | None
    market: str | None
    event_type: str
    impact: float
    half_life_days: int
    summary: str
    matched: list[str]


def _hits(text: str, words: list[str]) -> list[str]:
    return [w for w in words if w in text]


def classify(title: str, summary: str = "") -> Classified | None:
    raw = html.unescape(re.sub(r"<[^>]+>", " ", f"{title}. {summary}"))
    t = " " + raw.lower() + " "
    if not _hits(t, TOURISM):
        return None
    city = max(CITY_WORDS, key=lambda c: len(_hits(t, CITY_WORDS[c])))
    city = city if _hits(t, CITY_WORDS[city]) else None
    mk = max(MARKET_WORDS, key=lambda m: len(_hits(t, MARKET_WORDS[m])))
    market = mk if _hits(t, MARKET_WORDS[mk]) else None
    # causes outrank consequences: «a storm cancels flights» is a weather event, «visa-free → new flights» a visa event
    weight = {"weather": 3, "visa": 2.5, "politics": 2, "flights": 1, "festival": 1, "macro": 0.5}
    scores = {k: len(_hits(t, v)) * weight[k] for k, v in TYPE_WORDS.items()}
    etype = max(scores, key=scores.get) if max(scores.values()) else "macro"
    pos, neg = len(_hits(t, POS)), len(_hits(t, NEG))
    sign = 0 if pos == neg else (1 if pos > neg else -1)
    if etype == "weather":
        sign = -1 if _hits(t, TYPE_WORDS["weather"]) else sign
    impact = round(sign * BASE_IMPACT[etype] * (1.0 if market or city else 0.6), 2)
    lead = re.split(r"(?<=[.!?])\s", re.sub(r"\s+", " ", raw).strip())
    short = lead[1] if len(lead) > 1 and len(lead[1]) > 30 else lead[0]
    return Classified(city, market, etype, impact, HALF_LIFE[etype], short[:280],
                      _hits(t, TYPE_WORDS[etype]) + (_hits(t, POS) if sign > 0 else _hits(t, NEG)))
