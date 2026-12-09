"""RSS collector: every 30 min, classify with the free rule-based classifier (nlg/classify.py) and store events.

Feed URLs must be verified on the server (outbound access); dead feeds are skipped and logged.
"""
from __future__ import annotations

import logging
from datetime import datetime
from time import mktime

import feedparser
from sqlalchemy import select

from ..db import SessionLocal
from ..models import City, NewsEvent, NewsRaw, Source
from ..nlg.classify import classify

log = logging.getLogger(__name__)
FEEDS = {
    "vnexpress": "https://vnexpress.net/rss/du-lich.rss",
    "tuoitre": "https://tuoitre.vn/rss/du-lich.rss",
    "vietnamplus": "https://www.vietnamplus.vn/rss/du-lich-301.rss",
    # source markets (verify URLs on the server; dead feeds are skipped and logged)
    # "ator": "https://www.atorus.ru/rss.xml",  # АТОР: this URL returns 404 — off until a working feed is verified
    "yonhap_en": "https://en.yna.co.kr/RSS/news.xml",  # Korea: policy, airlines, consumer sentiment
}


def collect() -> int:
    """Fetch feeds (cached, revalidated), classify, store. Re-seen URLs cost nothing."""
    from . import http

    n = 0
    with SessionLocal() as db:
        ids = {c.iata: c.id for c in db.scalars(select(City))}
        for name, url in FEEDS.items():
            try:
                feed = feedparser.parse(http.get(url, ttl=1800, as_text=True))
            except Exception:  # noqa: BLE001
                log.exception("rss %s failed", name)
                continue
            for e in feed.entries:
                link = e.get("link")
                if not link or db.scalar(select(NewsRaw.id).where(NewsRaw.url == link)):
                    continue
                ts = e.get("published_parsed")
                published = datetime.fromtimestamp(mktime(ts)) if ts else datetime.utcnow()
                title, summary = e.get("title", ""), e.get("summary", "")
                db.add(NewsRaw(url=link, feed=name, title=title, summary=summary[:4000], published_at=published, processed=True))
                c = classify(title, summary)
                if not c:
                    continue
                # one language in, both UI languages out: the original title is kept as is (no machine translation)
                db.add(NewsEvent(published_at=published, source_url=link, source_name=name, city_id=ids.get(c.city or ""),
                                 event_type=c.event_type, impact_score=c.impact, market=c.market, half_life_days=c.half_life_days,
                                 title_ru=title[:500], title_en=title[:500], summary_ru=c.summary, summary_en=c.summary,
                                 source_id="rss"))
                n += 1
        src = db.get(Source, "rss")
        if src:
            src.last_success_at = datetime.utcnow()
        db.commit()
    return n
