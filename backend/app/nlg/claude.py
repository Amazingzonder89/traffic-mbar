"""Stage 2: Claude for text only (ТЗ §6 LLM-слой, §11 галлюцинации).

1. enrich_pending(): raw RSS → events with city, type, impact_score, RU/EN summary (JSON output).
2. explain(): given computed numbers + top-3 drivers → 3–5 sentences «Вывод → Драйверы → Рекомендация».
Every number in Claude's output must already be in the input; otherwise the template text is kept.
Disabled until ANTHROPIC_API_KEY is set.
"""
from __future__ import annotations

import json
import logging
import re

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)
NUM = re.compile(r"[-+−]?\d[\d\s.,]*")

SYSTEM_EXPLAIN = (
    "Ты пишешь короткие пояснения к прогнозу туристического потока для владельцев кафе и отелей во Вьетнаме. "
    "Формат: вывод → драйверы → рекомендация, 3–5 предложений, без канцелярита. "
    "ЗАПРЕЩЕНО писать любые числа, которых нет во входных данных. Не округляй и не пересчитывай числа."
)
SYSTEM_NEWS = (
    "Classify news that can change tourist flows to Vietnam. Return JSON: {city_iata|null, "
    "market: RU|KR|CN|KZ|JP|TW|null (the origin country whose travellers are affected, null = all), "
    "event_type: visa|flights|festival|weather|macro|politics, impact_score: -1..1 (effect on arrivals), "
    "half_life_days: 3..60 (how long the effect lasts: a storm ~5, a new route ~45, a visa rule ~60), "
    "title_ru, title_en, summary_ru, summary_en}. Politics includes sanctions, travel advisories, payment or flight "
    "restrictions, diplomatic tension or warming. Summaries: one sentence, no numbers that are not in the article."
)


def _numbers(text: str) -> set[str]:
    return {re.sub(r"[\s,.]", "", m.group()).lstrip("+-−") for m in NUM.finditer(text)}


def numbers_ok(output: str, allowed_input: str) -> bool:
    """True if every number in output appears in the input (format-insensitive)."""
    return _numbers(output) <= _numbers(allowed_input)


def _call(system: str, user: str, max_tokens=400) -> str | None:
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    r = httpx.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
        "x-api-key": s.anthropic_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": s.anthropic_model, "max_tokens": max_tokens, "system": system,
              "messages": [{"role": "user", "content": user}]})
    r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json().get("content", []))


def explain(facts: dict, lang: str, fallback: str) -> tuple[str, str]:
    """Returns (text, kind) where kind is 'llm' or 'template'."""
    inp = json.dumps(facts, ensure_ascii=False)
    try:
        out = _call(SYSTEM_EXPLAIN + (" Пиши по-русски." if lang == "ru" else " Write in English."), inp)
    except Exception:
        log.exception("claude explain failed")
        out = None
    if out and numbers_ok(out, inp):
        return out.strip(), "llm"
    return fallback, "template"


def enrich_pending(limit: int = 50) -> int:
    if not get_settings().anthropic_api_key:
        log.info("claude: no key, news enrichment skipped")
        return 0
    from datetime import datetime

    from sqlalchemy import select

    from ..db import SessionLocal
    from ..models import City, NewsEvent, NewsRaw

    n = 0
    with SessionLocal() as db:
        ids = {c.iata: c.id for c in db.scalars(select(City))}
        for raw in db.scalars(select(NewsRaw).where(~NewsRaw.processed).limit(limit)):
            try:
                out = _call(SYSTEM_NEWS, f"{raw.title}\n\n{raw.summary}", 600)
                data = json.loads(out[out.index("{"): out.rindex("}") + 1]) if out else None
                if data and numbers_ok(data["summary_ru"] + data["summary_en"], raw.title + raw.summary):
                    db.add(NewsEvent(published_at=raw.published_at, source_url=raw.url, source_name=raw.feed,
                                     city_id=ids.get(data.get("city_iata") or ""), event_type=data["event_type"],
                                     market=(data.get("market") or None), half_life_days=int(data.get("half_life_days") or 14),
                                     impact_score=max(-1, min(1, float(data["impact_score"]))),
                                     title_ru=data["title_ru"], title_en=data["title_en"],
                                     summary_ru=data["summary_ru"], summary_en=data["summary_en"], source_id="rss"))
                    n += 1
                raw.processed = True
            except Exception:
                log.exception("news enrich failed for %s", raw.url)
        db.commit()
    return n
