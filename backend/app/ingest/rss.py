"""RSS collector (ТЗ §3 №8): every 30 min, store raw items; Claude enrichment runs once a day (stage 2).

Feed URLs must be verified on the server (outbound access); dead feeds are skipped and logged.
"""
from __future__ import annotations

import logging
from datetime import datetime
from time import mktime

import feedparser
from sqlalchemy import select

from ..db import SessionLocal
from ..models import NewsRaw, Source

log = logging.getLogger(__name__)
FEEDS = {
    "vnexpress": "https://vnexpress.net/rss/du-lich.rss",
    "tuoitre": "https://tuoitre.vn/rss/du-lich.rss",
    "vietnamplus": "https://www.vietnamplus.vn/rss/du-lich-301.rss",
    # source markets (verify URLs on the server; dead feeds are skipped and logged)
    "ator": "https://www.atorus.ru/rss.xml",  # Russian outbound tourism (АТОР)
    "yonhap_en": "https://en.yna.co.kr/RSS/news.xml",  # Korea: policy, airlines, consumer sentiment
}
KEYWORDS = ("du lịch", "du khách", "khách quốc tế", "đường bay", "chuyến bay", "visa", "thị thực", "lễ hội",
            "bão", "sân bay", "tourism", "tourist", "flight", "festival",
            "вьетнам", "нячанг", "фукуок", "чартер", "vietnam", "nha trang", "da nang", "airline")


def collect() -> int:
    n = 0
    with SessionLocal() as db:
        for name, url in FEEDS.items():
            try:
                feed = feedparser.parse(url)
                for e in feed.entries:
                    text = f"{e.get('title', '')} {e.get('summary', '')}".lower()
                    if not any(k in text for k in KEYWORDS):
                        continue
                    link = e.get("link")
                    if not link or db.scalar(select(NewsRaw.id).where(NewsRaw.url == link)):
                        continue
                    ts = e.get("published_parsed")
                    db.add(NewsRaw(url=link, feed=name, title=e.get("title", ""), summary=e.get("summary", "")[:4000],
                                   published_at=datetime.fromtimestamp(mktime(ts)) if ts else datetime.utcnow()))
                    n += 1
            except Exception:
                log.exception("rss %s failed", name)
        src = db.get(Source, "rss")
        if src:
            src.last_success_at = datetime.utcnow()
        db.commit()
    return n
