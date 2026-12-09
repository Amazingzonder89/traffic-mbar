"""CLI: python -m app.cli bootstrap [--with-official] | migrate | daily | official | provinces | rss | signals | forecast | status | import-stats <file.csv> [--dry-run] | export <dir>"""
from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

from sqlalchemy import select

from sqlalchemy import select  # noqa: E402

from .db import SessionLocal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def bootstrap(backtest: bool = True):
    from .ingest.seed import seed_demo, seed_reference
    from .report import rebuild_all

    t = time.time()
    seed_reference()
    seed_demo()
    load_official_seed()
    rebuild_all(run_backtest=backtest)
    logging.info("bootstrap done in %.0fs", time.time() - t)


def load_official_seed():
    """Verified official figures (with sources) shipped in the repo, then calibrate the demo history to them.
    On the server, `official` backfills full history from NSO automatically and replaces both."""
    from .ingest.seed import calibrate_demo
    from .ingest.stats_csv import import_csv

    p = Path(__file__).resolve().parent.parent / "templates" / "official_seed.csv"
    rep = import_csv(p.read_text(encoding="utf-8"), source_id="official_seed")
    logging.info("official seed: %s rows, %s errors", rep.written, len(rep.errors))
    calibrate_demo()


def status():
    """Health summary for the owner: when each source last worked, report age, quarantined values. No secrets."""
    from datetime import datetime, timezone

    from .ingest.reference import DISABLED
    from .models import ReportCache, Source
    with SessionLocal() as db:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        print("Источники:")
        for s in db.scalars(select(Source).order_by(Source.kind, Source.id)):
            if s.id.startswith("demo") or s.id.endswith("_ytd"):
                continue
            if s.id in DISABLED:
                print(f"  выкл    {s.name} — {DISABLED[s.id]}")
                continue
            ok = s.last_success_at
            err = s.last_error_at and (not ok or s.last_error_at > ok)
            age = f"{(now - ok.replace(tzinfo=None)).total_seconds() / 3600:.0f} ч назад" if ok else "ещё не было"
            mark = "ОШИБКА" if err else ("ок    " if ok else "—     ")
            print(f"  {mark}  {s.name}: {age}" + (f" — {s.last_error[:120]}" if err else ""))
        rc = db.get(ReportCache, "INDEX")
        if rc:
            print(f"Отчёты пересчитаны: {(now - rc.built_at.replace(tzinfo=None)).total_seconds() / 3600:.0f} ч назад, режим данных: {rc.payload.get('data_mode')}")


def export(out_dir: str):
    """Dump report_cache as static JSON (frontend 'static' data mode / CDN snapshot)."""
    from .models import ReportCache

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        for rc in db.scalars(select(ReportCache)).all():
            (out / f"{rc.scope}.json").write_text(json.dumps(rc.payload, ensure_ascii=False, separators=(",", ":")))
        from . import catalog

        (out / "SOURCES.json").write_text(json.dumps(catalog.sources_page(db), ensure_ascii=False, separators=(",", ":")))
    logging.info("exported to %s", out)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "bootstrap"
    if cmd == "bootstrap":
        bootstrap("--no-backtest" not in sys.argv)
        if "--with-official" in sys.argv:  # on the server: full automatic backfill from NSO, then rebuild
            from .ingest import official
            from .report import rebuild_all

            logging.info("official backfill: %s", official.collect_all())
            rebuild_all()
    elif cmd == "forecast":
        from .report import rebuild_all

        rebuild_all(run_backtest="--no-backtest" not in sys.argv)
    elif cmd == "ingest":
        from .tasks import ingest_all

        ingest_all()
    elif cmd == "import-stats":
        from .ingest.stats_csv import import_csv

        rep = import_csv(Path(sys.argv[2]).read_text(encoding="utf-8"), dry_run="--dry-run" in sys.argv)
        print(f"rows={rep.rows} written={rep.written}")
        for e in rep.errors + rep.warnings:
            print(" ", e)
    elif cmd == "migrate":
        from .db import init_db
        from .ingest.seed import seed_reference

        init_db()
        seed_reference()  # new cities / sources from reference.py; data is untouched
        print("ok")
    elif cmd == "rss":
        from .ingest import rss

        print("rss events:", rss.collect())
    elif cmd == "provinces":
        from .ingest import official

        r = official.collect_provinces()
        print({k: (v if k != "rejected" else len(v)) for k, v in r.items()})
        if r.get("saved"):
            from .report import rebuild_all
            rebuild_all()
    elif cmd == "daily":  # signals → official check → reports (models refit only if data changed)
        from .config import get_settings
        from .ingest import official
        from .report import rebuild_all

        if get_settings().live_signals:
            from .ingest.signals_live import fetch_all
            logging.info("signals: %s", fetch_all())
        res = official.collect_nso(since=__import__("datetime").date.today().replace(day=1) - __import__("datetime").timedelta(days=120))
        logging.info("nso: posts=%s saved=%s quarantined=%s", res["posts"], res["saved"], len(res["rejected"]))
        official.collect_pxweb_annual()
        rebuild_all()
    elif cmd == "flights":  # AeroDataBox free plan: last 12 h of arrivals per airport; cron runs it at 00:05 and 12:05
        from .config import get_settings
        from .ingest import aerodatabox

        if not get_settings().aerodatabox_key:
            print("AeroDataBox: ключ не задан (AERODATABOX_KEY в /srv/traffic/.env) — пропуск")
        else:
            for iata in [a.strip() for a in get_settings().aerodatabox_airports.split(",") if a.strip()]:
                print(f"{iata}: {aerodatabox.run(iata, hours_back=12)} строк")
            print(f"израсходовано за месяц: {aerodatabox.units_used()} из {get_settings().aerodatabox_monthly_units} единиц")
    elif cmd == "status":
        status()
    elif cmd == "official":
        from .ingest import official

        print(official.collect_all())
    elif cmd == "signals":
        from .ingest.signals_live import fetch_all

        print(fetch_all())
    elif cmd == "export":
        export(sys.argv[2])
    else:
        print(__doc__)
