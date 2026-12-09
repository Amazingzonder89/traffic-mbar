"""Prophet forecast (ТЗ §6): multiplicative seasonality + Vietnamese holidays.

* COVID window (2020-02 .. 2022-12) is masked (y = NaN) — Prophet interpolates the trend over it.
* Horizon totals (7/30/90 days) and their 80% / 95% intervals come from summing posterior
  predictive samples day by day, not from adding daily bounds (which would overstate the width).
* Drivers = mean multiplicative components over the horizon (holidays, yearly seasonality) and the
  trend change vs the same dates a year earlier.
* Backtest: rolling origins over the last 12 months; MAPE > 25 % → low-reliability flag.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd

logging.getLogger("prophet").setLevel(logging.WARNING)
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)

MODEL_VERSION = "prophet-1.5-mult-v1"
HORIZONS = (7, 30, 90)
COVID = (pd.Timestamp("2020-02-01"), pd.Timestamp("2022-12-31"))
MAPE_WARN = 25.0


@dataclass
class HorizonResult:
    horizon: int
    start: date
    point: float
    lo80: float
    hi80: float
    lo95: float
    hi95: float
    daily: pd.DataFrame  # ds, yhat, lo80, hi80, lo95, hi95
    drivers: list[dict] = field(default_factory=list)
    samples: np.ndarray | None = None  # (days, n) posterior predictive samples
    calibrated: bool = False


def _prophet(holidays: pd.DataFrame):
    from prophet import Prophet

    return Prophet(
        seasonality_mode="multiplicative",
        yearly_seasonality=10,
        weekly_seasonality=3,
        daily_seasonality=False,
        holidays=holidays if len(holidays) else None,
        holidays_prior_scale=5.0,
        changepoint_prior_scale=0.08,
        interval_width=0.8,
        uncertainty_samples=300,  # enough after backtest calibration; halves predict time
    )


def _train_frame(df: pd.DataFrame) -> pd.DataFrame:
    t = df[["ds", "y"]].copy()
    t.loc[(t["ds"] >= COVID[0]) & (t["ds"] <= COVID[1]), "y"] = np.nan
    return t


def fit(df: pd.DataFrame, holidays: pd.DataFrame):
    m = _prophet(holidays)
    m.fit(_train_frame(df))
    return m


def predict_horizons(m, last_ds: pd.Timestamp, holiday_names: dict[str, tuple[str, str, str]]) -> dict[int, HorizonResult]:
    hmax = max(HORIZONS)
    future = pd.DataFrame({"ds": pd.date_range(last_ds + pd.Timedelta(days=1), periods=hmax, freq="D")})
    fc = m.predict(future)
    samples = m.predictive_samples(future)["yhat"]  # (days, n_samples)
    samples = np.clip(samples, 0, None)
    # Trend a year earlier, for the "trend vs last year" driver
    past = pd.DataFrame({"ds": future["ds"] - pd.DateOffset(years=1)})
    trend_ly = m.predict(past)["trend"].to_numpy()
    out = {}
    for h in HORIZONS:
        tot = samples[:h].sum(axis=0)
        daily = pd.DataFrame({
            "ds": future["ds"][:h], "yhat": fc["yhat"][:h].clip(lower=0),
            "lo80": np.percentile(samples[:h], 10, axis=1), "hi80": np.percentile(samples[:h], 90, axis=1),
            "lo95": np.percentile(samples[:h], 2.5, axis=1), "hi95": np.percentile(samples[:h], 97.5, axis=1),
        })
        point = float(fc["yhat"][:h].clip(lower=0).sum())
        res = HorizonResult(h, future["ds"][0].date(), point,
                            float(np.percentile(tot, 10)), float(np.percentile(tot, 90)),
                            float(np.percentile(tot, 2.5)), float(np.percentile(tot, 97.5)), daily)
        res.samples = samples[:h]
        res.drivers = _drivers(fc.iloc[:h], trend_ly[:h], holiday_names)
        out[h] = res
    return out


def _drivers(fc: pd.DataFrame, trend_ly: np.ndarray, names: dict[str, tuple[str, str, str]]) -> list[dict]:
    w = fc["trend"].to_numpy()
    drivers = []
    # Holidays: each holiday column is a multiplicative fraction of trend.
    for key, (ru, en, vi) in names.items():
        if key in fc and np.abs(fc[key]).max() > 1e-4:
            pct = float(np.average(fc[key], weights=w) * 100)
            drivers.append({"key": f"holiday:{key}", "kind": "holiday", "pct": pct, "label_ru": ru, "label_en": en, "label_vi": vi})
    if "yearly" in fc:
        pct = float(np.average(fc["yearly"], weights=w) * 100)
        drivers.append({"key": "season", "kind": "season", "pct": pct,
                        "label_ru": "Сезонность" + (" — высокий сезон" if pct > 0 else " — низкий сезон"),
                        "label_en": "Seasonality" + (" — high season" if pct > 0 else " — low season"),
                        "label_vi": "Mùa vụ" + (" — mùa cao điểm" if pct > 0 else " — mùa thấp điểm")})
    tr = float((w.sum() / max(trend_ly.sum(), 1e-9) - 1) * 100)
    drivers.append({"key": "trend", "kind": "trend", "pct": tr,
                    "label_ru": "Долгосрочный тренд к прошлому году", "label_en": "Long-term trend vs last year",
                    "label_vi": "Xu hướng dài hạn so với năm trước"})
    drivers.sort(key=lambda d: -abs(d["pct"]))
    return drivers[:3]


def snaive_growth(y: pd.Series, start: pd.Timestamp, days: int) -> np.ndarray:
    """Seasonal naive with growth: the same days last year (52 weeks back, so weekdays align) × the
    recent growth (last 8 weeks vs the same weeks a year earlier). Costs nothing; strong on short horizons."""
    idx = pd.date_range(start, periods=days, freq="D")
    ly = y.reindex(idx - pd.Timedelta(days=364)).to_numpy()
    recent = y[(y.index >= start - pd.Timedelta(days=56)) & (y.index < start)]
    base = y.reindex(recent.index - pd.Timedelta(days=364))
    g = recent.sum() / base.sum() if base.notna().all() and base.sum() > 0 else 1.0
    g = float(np.clip(g, 0.5, 2.0))
    return np.nan_to_num(ly, nan=float(np.nanmean(ly)) if np.isfinite(np.nanmean(ly)) else 0.0) * g


def backtest(df: pd.DataFrame, holidays: pd.DataFrame, origins: int = 6, step_days: int = 60) -> dict:
    """Rolling-origin MAPE (%) of horizon totals over the last ~12 months, for Prophet, the seasonal-naive
    model and their inverse-MAPE² blend. Run only when the model is refitted (see ModelCache)."""
    last = df["ds"].max()
    y = df.set_index("ds")["y"]
    errs = {k: {h: [] for h in HORIZONS} for k in ("prophet", "snaive")}
    preds = []
    for k in range(origins, 0, -1):
        origin = last - pd.Timedelta(days=k * step_days + max(HORIZONS))
        train = df[df["ds"] <= origin]
        if len(train) < 400:
            continue
        m = fit(train, holidays)
        fut = pd.DataFrame({"ds": pd.date_range(origin + pd.Timedelta(days=1), periods=max(HORIZONS), freq="D")})
        yp = m.predict(fut)["yhat"].clip(lower=0).to_numpy()
        ys = snaive_growth(y[y.index <= origin], fut["ds"][0], max(HORIZONS))
        act = y.reindex(fut["ds"]).to_numpy()
        preds.append((yp, ys, act))
        for h in HORIZONS:
            a = np.nansum(act[:h])
            if a > 0:
                errs["prophet"][h].append(abs(yp[:h].sum() - a) / a * 100)
                errs["snaive"][h].append(abs(ys[:h].sum() - a) / a * 100)
    mape = {k: {h: (float(np.mean(v)) if v else float("nan")) for h, v in e.items()} for k, e in errs.items()}
    weights, blend = {}, {}
    for h in HORIZONS:
        mp, ms = mape["prophet"][h], mape["snaive"][h]
        if mp == mp and ms == ms:
            wp = (1 / max(mp, 0.5) ** 2) / (1 / max(mp, 0.5) ** 2 + 1 / max(ms, 0.5) ** 2)
        else:
            wp = 1.0
        weights[h] = wp
        e = [abs(wp * yp[:h].sum() + (1 - wp) * ys[:h].sum() - np.nansum(act[:h])) / np.nansum(act[:h]) * 100
             for yp, ys, act in preds if np.nansum(act[:h]) > 0]
        blend[h] = float(np.mean(e)) if e else float("nan")
    return {"mape": mape, "weights": weights, "blend": blend}


def blend_into(r: "HorizonResult", y: pd.Series, wp: float) -> None:
    """Shift the Prophet result to the ensemble point forecast; Prophet's (calibrated) spread is kept."""
    if wp >= 0.999:
        return
    start = pd.Timestamp(r.start)
    s = snaive_growth(y, start, r.horizon)
    yhat = r.daily["yhat"].to_numpy()
    new = wp * yhat + (1 - wp) * s
    shift = new - yhat
    r.daily["yhat"] = new
    for c in ("lo80", "hi80", "lo95", "hi95"):
        r.daily[c] = np.clip(r.daily[c].to_numpy() + shift, 0, None)
    if r.samples is not None:
        r.samples = np.clip(r.samples + shift[:, None], 0, None)
    r.point = float(new.sum())
    tot = r.samples.sum(axis=0) if r.samples is not None else None
    if tot is not None:
        r.lo80, r.hi80 = float(np.percentile(tot, 10)), float(np.percentile(tot, 90))
        r.lo95, r.hi95 = float(np.percentile(tot, 2.5)), float(np.percentile(tot, 97.5))


def to_json(m) -> str:
    from prophet.serialize import model_to_json
    return model_to_json(m)


def from_json(s: str):
    from prophet.serialize import model_from_json
    return model_from_json(s)


def calibrate(r: HorizonResult, mape: float) -> None:
    """Widen intervals to the error actually observed in backtesting.

    Prophet's samples only carry trend + observation noise; summed over days the noise averages out
    and intervals get unrealistically narrow. We combine the sample spread with the backtest error
    (MAE ≈ 0.8σ for a normal error) and rescale samples around the point forecast, so daily bands,
    weekly bands and horizon totals stay consistent.
    """
    if mape != mape or r.samples is None:  # NaN: no backtest → keep raw (UI marks "не откалиброван")
        return
    tot = r.samples.sum(axis=0)
    sd_s = np.std(tot) / max(r.point, 1.0)
    sd_bt = 1.2533 * mape / 100
    sd = float(np.sqrt(sd_s ** 2 + sd_bt ** 2))
    k = sd / max(sd_s, 1e-6)
    yhat = r.daily["yhat"].to_numpy()[:, None]
    r.samples = np.clip(yhat + (r.samples - yhat) * k, 0, None)
    tot = r.samples.sum(axis=0)
    r.lo80, r.hi80 = float(np.percentile(tot, 10)), float(np.percentile(tot, 90))
    r.lo95, r.hi95 = float(np.percentile(tot, 2.5)), float(np.percentile(tot, 97.5))
    r.daily["lo80"] = np.percentile(r.samples, 10, axis=1)
    r.daily["hi80"] = np.percentile(r.samples, 90, axis=1)
    r.daily["lo95"] = np.percentile(r.samples, 2.5, axis=1)
    r.daily["hi95"] = np.percentile(r.samples, 97.5, axis=1)
    r.calibrated = True
