"""Build the daily target series the model trains on.

Official statistics are monthly (NSO / Cục Du lịch / provinces, via CSV); the high-frequency proxy is airport arrivals when available.
daily visitors = monthly total × within-month weight, where the weight comes from flights when
we have them for that month, otherwise from a weekday profile. The current, not-yet-published
month is nowcast from flights × (visitors per flight over the last 3 published months) and flagged
as an estimate.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import func, select

from ..models import City, FlightArrival, Holiday, VisitorStat

WEEKDAY_PROFILE = np.array([0.95, 0.94, 0.95, 0.98, 1.06, 1.08, 1.04])


def monthly_stats(db, city_id: int | None) -> pd.DataFrame:
    """Monthly international/domestic. When several sources cover the same month, real sources win over demo
    and the latest upload wins (no double counting)."""
    q = (select(VisitorStat.period, VisitorStat.visitors_type, VisitorStat.value, VisitorStat.is_estimate,
                VisitorStat.source_id, VisitorStat.id)
         .where(VisitorStat.period_type == "month",
                VisitorStat.city_id.is_(None) if city_id is None else VisitorStat.city_id == city_id))
    rows = db.execute(q).all()
    if not rows:
        return pd.DataFrame(columns=["international", "domestic", "total", "is_estimate"])
    df = pd.DataFrame(rows, columns=["period", "type", "value", "est", "src", "id"])
    df["prio"] = df["src"].str.startswith("demo").map({True: 0, False: 1})
    df = df.sort_values(["prio", "id"]).drop_duplicates(["period", "type"], keep="last")
    piv = df.pivot_table(index="period", columns="type", values="value", aggfunc="sum").fillna(0.0)
    for col in ("international", "domestic"):
        if col not in piv:
            piv[col] = 0.0
    piv["total"] = piv["international"] + piv["domestic"]
    piv["is_estimate"] = df.groupby("period")["est"].max().astype(bool)
    piv["demo"] = df.groupby("period")["prio"].max() == 0  # a month is demo only if no real source covers it
    piv.index = pd.to_datetime(piv.index)
    return piv.sort_index()


def daily_flights(db, iata: str) -> pd.Series:
    q = (select(func.date(FlightArrival.date_hour), func.sum(FlightArrival.flight_count))
         .where(FlightArrival.airport_iata == iata).group_by(func.date(FlightArrival.date_hour)))
    rows = db.execute(q).all()
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series({pd.Timestamp(d): float(n) for d, n in rows}).sort_index()
    return s


def flights_by_country(db, iata: str, since: date) -> pd.Series:
    q = (select(FlightArrival.origin_country, func.sum(FlightArrival.flight_count))
         .where(FlightArrival.airport_iata == iata, FlightArrival.date_hour >= since)
         .group_by(FlightArrival.origin_country))
    return pd.Series({cc: float(n) for cc, n in db.execute(q).all()}).sort_values(ascending=False)


def build_daily(db, scope: str, today: date) -> pd.DataFrame:
    """Returns DataFrame[ds, y, is_estimate] up to yesterday."""
    city = None if scope == "VN" else db.scalar(select(City).where(City.iata == scope))
    m = monthly_stats(db, None if city is None else city.id)
    if m.empty:
        return pd.DataFrame(columns=["ds", "y", "is_estimate"])
    col = "international" if city is None else "total"
    fl = daily_flights(db, scope) if city is not None else pd.Series(dtype=float)
    parts = []
    for period, row in m.iterrows():
        days = pd.date_range(period, period + pd.offsets.MonthEnd(0), freq="D")
        f = fl.reindex(days)
        if f.notna().all() and f.sum() > 0:
            w = (f / f.sum()).to_numpy()
        else:
            w = WEEKDAY_PROFILE[days.weekday]
            w = w / w.sum()
        parts.append(pd.DataFrame({"ds": days, "y": row[col] * w, "is_estimate": bool(row["is_estimate"])}))
    df = pd.concat(parts, ignore_index=True)
    yesterday = pd.Timestamp(today - timedelta(days=1))
    last = df["ds"].max()
    if last < yesterday:
        nd = pd.date_range(last + pd.Timedelta(days=1), yesterday, freq="D")
        if len(fl) and fl.reindex(nd).notna().all():
            ref = df[df["ds"] > last - pd.Timedelta(days=91)].set_index("ds")["y"]
            ratio = ref.sum() / max(fl.reindex(ref.index).sum(), 1.0)
            y = fl.reindex(nd).to_numpy() * ratio
        else:  # no proxy: carry the same period last year scaled by trailing YoY
            ly = df.set_index("ds")["y"].reindex(nd - pd.DateOffset(years=1)).to_numpy()
            r3 = df.tail(90)["y"].sum() / max(df.set_index("ds")["y"].reindex(
                df.tail(90)["ds"] - pd.DateOffset(years=1)).sum(), 1.0)
            y = np.nan_to_num(ly) * r3
        df = pd.concat([df, pd.DataFrame({"ds": nd, "y": y, "is_estimate": True})], ignore_index=True)
    return df


def holidays_df(db, city_id: int | None) -> pd.DataFrame:
    q = select(Holiday).where((Holiday.city_id.is_(None)) | (Holiday.city_id == city_id))
    hs = db.scalars(q).all()
    return pd.DataFrame([{"holiday": h.key, "ds": pd.Timestamp(h.day), "lower_window": h.lower_window,
                          "upper_window": h.upper_window} for h in hs])
