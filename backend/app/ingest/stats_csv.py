"""Official statistics without paid APIs: a CSV you fill once a month from free public releases.

Where the numbers come from (all free, no registration):
* Cục Thống kê (NSO, nso.gov.vn) — monthly socio-economic report, ~3rd–6th of the next month:
  total international arrivals, by mode and by top markets.
* Cục Du lịch Quốc gia (vietnamtourism.gov.vn) — monthly «Khách quốc tế đến Việt Nam» with a by-market table.
* Sở VHTTDL of each province (e.g. Khánh Hòa) — monthly total / international / domestic, and market shares
  in quarterly or half-year reports.

CSV columns (UTF-8, comma):
    scope        VN | city IATA (CXR, PQC …)
    period       YYYY-MM  (month the figure is for)
    metric       international | domestic | total | market | share
    market       ALL, or RU / KR / CN / KZ / JP / TW … (for metric = market or share)
    value        number of arrivals (for share: percent, e.g. 40)
    source       short text: who published it
    estimate     1 if «ước đạt»/preliminary (optional)
Re-importing the same row updates it (later revisions win).
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select

from ..db import SessionLocal
from ..models import City, CityMarketShare, MarketArrival, Source, VisitorStat
from .markets import MARKETS

METRICS = {"international", "domestic", "total", "market", "market_ytd", "share", "international_ytd", "domestic_ytd"}


@dataclass
class ImportReport:
    rows: int = 0
    written: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _num(s: str) -> float:
    s = s.strip().replace(" ", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):  # Vietnamese 1.234.567,5
        s = s.replace(".", "").replace(",", ".")
    return float(s.replace(",", ""))


def import_csv(text: str, dry_run: bool = False, source_id: str = "csv_upload") -> ImportReport:
    rep = ImportReport()
    with SessionLocal() as db:
        cities = {c.iata: c for c in db.scalars(select(City))}
        if not db.get(Source, source_id):
            db.add(Source(id=source_id, name="Загрузка статистики (CSV)", kind="stats"))
            db.flush()
        for i, r in enumerate(csv.DictReader(io.StringIO(text.lstrip("﻿"))), start=2):
            rep.rows += 1
            try:
                scope = r["scope"].strip().upper()
                y, m = map(int, r["period"].strip()[:7].split("-"))
                period = date(y, m, 1)
                metric = r["metric"].strip().lower()
                market = (r.get("market") or "ALL").strip().upper()
                value = _num(r["value"])
                est = (r.get("estimate") or "").strip() in ("1", "true", "yes", "да")
                if metric not in METRICS:
                    raise ValueError(f"metric «{metric}» — ожидается {sorted(METRICS)}")
                if scope != "VN" and scope not in cities:
                    raise ValueError(f"неизвестный scope «{scope}» (VN или IATA города)")
                if metric in ("market", "share") and market not in MARKETS:
                    rep.warnings.append(f"строка {i}: рынок {market} не отслеживается сигналами — сохраняем как статистику")
                if value < 0 or (metric == "share" and value > 100):
                    raise ValueError("значение вне допустимого диапазона")
                if dry_run:
                    continue
                if metric in ("international", "domestic"):
                    cid = None if scope == "VN" else cities[scope].id
                    ex = db.scalar(select(VisitorStat).filter_by(city_id=cid, period_type="month", period=period,
                                                                 visitors_type=metric, source_id=source_id))
                    if ex:
                        ex.value, ex.is_estimate = value, est
                    else:
                        db.add(VisitorStat(city_id=cid, period_type="month", period=period, visitors_type=metric,
                                           value=value, is_estimate=est, source_id=source_id))
                elif metric in ("international_ytd", "domestic_ytd"):
                    # year-to-date anchors: used to calibrate estimated history, never drawn as a month
                    cid = None if scope == "VN" else cities[scope].id
                    vt = metric.replace("_ytd", "")
                    ex = db.scalar(select(VisitorStat).filter_by(city_id=cid, period_type="ytd", period=period,
                                                                 visitors_type=vt, source_id=source_id))
                    if ex:
                        ex.value = value
                    else:
                        db.add(VisitorStat(city_id=cid, period_type="ytd", period=period, visitors_type=vt, value=value,
                                           is_estimate=est, source_id=source_id))
                elif metric == "total":
                    rep.warnings.append(f"строка {i}: total сохранён только для сверки — для прогноза нужны international и domestic")
                    continue
                elif metric == "market":
                    ex = db.scalar(select(MarketArrival).filter_by(scope=scope, market=market, period=period, source_id=source_id))
                    if ex:
                        ex.value, ex.is_estimate = value, est
                    else:
                        db.add(MarketArrival(scope=scope, market=market, period=period, value=value, is_estimate=est, source_id=source_id))
                elif metric == "market_ytd":
                    from .official import Fact, _save_ytd
                    _save_ytd(db, Fact("VN", period, "market_ytd", value, market=market, months_ytd=period.month), source_id)
                elif metric == "share":
                    if scope == "VN":
                        raise ValueError("share задаётся для города, не для VN")
                    ex = db.scalar(select(CityMarketShare).filter_by(city_id=cities[scope].id, market=market, period=period))
                    note = (r.get("source") or "")[:200]
                    if ex:
                        ex.share, ex.note = value / 100, note
                    else:
                        db.add(CityMarketShare(city_id=cities[scope].id, market=market, period=period, share=value / 100, note=note))
                rep.written += 1
            except Exception as e:
                rep.errors.append(f"строка {i}: {e}")
        if dry_run or rep.errors:
            db.rollback()
            if rep.errors and not dry_run:
                rep.written = 0
        else:
            db.get(Source, source_id).last_success_at = __import__("datetime").datetime.utcnow()
            db.commit()
            # a series stitched from demo history and a few real months is misleading — say so
            for c in [None, *cities.values()]:
                cid = None if c is None else c.id
                real = db.scalar(select(func.count(VisitorStat.id)).where(VisitorStat.city_id.is_(cid) if cid is None else VisitorStat.city_id == cid,
                                                                    VisitorStat.source_id == source_id))
                if real and real < 36 * 2:
                    rep.warnings.append(f"{'VN' if c is None else c.iata}: реальных месяцев {(real + 1) // 2} — загрузите историю минимум за 3 года, "
                                        "иначе остальные месяцы ряда останутся демо")
    return rep


NSO_TOTAL = re.compile(
    r"khách quốc tế đến (?:nước ta|việt nam)\s+(?:trong\s+)?tháng\s+(\d{1,2})(?:/|\s+năm\s+)(\d{4})\s+(?:ước\s+)?đạt\s+([\d.,]+)\s+(triệu|nghìn)",
    re.IGNORECASE)


def parse_nso_total(text: str) -> tuple[date, float] | None:
    """Extracts «Khách quốc tế đến nước ta tháng 11/2026 ước đạt 2,02 triệu lượt người» → (2026-11-01, 2020000)."""
    m = NSO_TOTAL.search(text)
    if not m:
        return None
    mon, yr, num, unit = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4).lower()
    v = float(num.replace(".", "").replace(",", ".")) if "," in num else float(num)
    return date(yr, mon, 1), v * (1e6 if unit == "triệu" else 1e3)
