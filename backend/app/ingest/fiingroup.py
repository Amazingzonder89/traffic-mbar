"""FiinGroup Macro/GetTourists fetcher — ТЗ §3 №1. Disabled until FIINGROUP_KEY is set.

Incremental: asks only for periods after the latest stored one. The exact response schema is fixed
in the contract with FiinGroup; `parse()` maps the documented fields and is covered by a test fixture.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

import httpx
from sqlalchemy import func, select

from ..config import get_settings
from ..db import SessionLocal
from ..models import Source, VisitorStat

log = logging.getLogger(__name__)


def parse(payload: dict) -> list[dict]:
    rows = []
    for it in payload.get("items", payload.get("data", [])):
        y, m = int(it["year"]), int(it.get("month") or 1)
        ptype = "month" if it.get("month") else ("quarter" if it.get("quarter") else "year")
        if ptype == "quarter":
            m = (int(it["quarter"]) - 1) * 3 + 1
        rows.append(dict(city_id=None, period_type=ptype, period=date(y, m, 1), visitors_type="international",
                         value=float(it["value"]), source_id="fiingroup"))
    return rows


def run() -> int:
    s = get_settings()
    if not s.fiingroup_key:
        log.info("fiingroup: no key, skipped (demo data in use)")
        return 0
    with SessionLocal() as db:
        src = db.get(Source, "fiingroup")
        last = db.scalar(select(func.max(VisitorStat.period)).where(VisitorStat.source_id == "fiingroup"))
        try:
            r = httpx.get(f"{s.fiingroup_base_url}/Macro/GetTourists",
                          params={"from": (last or date(2015, 1, 1)).isoformat()},
                          headers={"Authorization": f"Bearer {s.fiingroup_key}"}, timeout=60)
            r.raise_for_status()
            n = 0
            for row in parse(r.json()):
                ex = db.scalar(select(VisitorStat).filter_by(city_id=None, period_type=row["period_type"],
                                                             period=row["period"], visitors_type="international",
                                                             source_id="fiingroup"))
                if ex:
                    ex.value = row["value"]
                else:
                    db.add(VisitorStat(**row))
                    n += 1
            src.last_success_at = datetime.utcnow()
            db.commit()
            return n
        except Exception as e:
            db.rollback()
            src.last_error_at, src.last_error = datetime.utcnow(), str(e)[:500]
            db.commit()
            log.exception("fiingroup failed")
            return 0
