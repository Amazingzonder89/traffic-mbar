"""Celery worker + beat schedule (ТЗ §3 «Стратегия экономии», §4 Ingestion layer)."""
from __future__ import annotations

import logging

from celery import Celery
from celery.schedules import crontab

from .config import get_settings

s = get_settings()
celery = Celery("traffic", broker=s.redis_url or "redis://localhost:6379/0", backend=s.redis_url)
celery.conf.timezone = "Asia/Ho_Chi_Minh"
celery.conf.beat_schedule = {
    # AeroDataBox (optional, free tier): hourly tick, calls only at 00/12 for the configured airports, budget-capped
    "flights": {"task": "app.tasks.fetch_flights", "schedule": crontab(minute=5)},
    "rss": {"task": "app.tasks.collect_rss", "schedule": crontab(minute="*/30")},
    # official statistics: NSO reports appear ~3rd–6th of the month; checking daily costs one cached request
    "official": {"task": "app.tasks.fetch_official", "schedule": crontab(hour=6, minute=10)},
    "provinces": {"task": "app.tasks.fetch_provinces", "schedule": crontab(minute=20, hour="*/6")},
    "signals": {"task": "app.tasks.fetch_signals", "schedule": crontab(hour=3, minute=40)},  # weather, FX, GDELT, search
    "forecast": {"task": "app.tasks.rebuild_reports", "schedule": crontab(hour=4, minute=40)},
}
log = logging.getLogger(__name__)


@celery.task
def fetch_flights():
    from .ingest import aerodatabox

    for iata in aerodatabox.due_airports():
        aerodatabox.run(iata, hours_back=12)


@celery.task
def collect_rss():
    from .ingest import rss

    rss.collect()


@celery.task
def fetch_official():
    from .ingest import official

    res = official.collect_nso(since=__import__("datetime").date.today().replace(day=1) - __import__("datetime").timedelta(days=120))
    official.collect_pxweb_annual()
    if res.get("saved"):
        rebuild_reports.delay()  # new month published → models refit (fingerprint changed)


@celery.task
def fetch_provinces():
    from .ingest import official

    if official.collect_provinces().get("saved"):
        rebuild_reports.delay()


@celery.task
def fetch_signals():
    if not s.live_signals:
        return
    from .ingest.signals_live import fetch_all

    fetch_all()


@celery.task
def rebuild_reports():
    from .ingest.seed import seed_demo
    from .report import rebuild_all

    if s.demo_mode:
        seed_demo()  # demo series roll forward daily; real sources are untouched
    rebuild_all()
    if s.redis_url:
        import redis

        r = redis.Redis.from_url(s.redis_url)
        for k in r.scan_iter("report:*"):
            r.delete(k)


def ingest_all():
    fetch_flights()
    collect_rss()
    fetch_signals()
