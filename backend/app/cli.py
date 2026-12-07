"""CLI: python -m app.cli bootstrap | ingest | signals | forecast | import-stats <file.csv> [--dry-run] | export <dir>"""
from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

from sqlalchemy import select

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


def export(out_dir: str):
    """Dump report_cache as static JSON (frontend 'static' data mode / CDN snapshot)."""
    from .models import ReportCache

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        for rc in db.scalars(select(ReportCache)).all():
            (out / f"{rc.scope}.json").write_text(json.dumps(rc.payload, ensure_ascii=False, separators=(",", ":")))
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
