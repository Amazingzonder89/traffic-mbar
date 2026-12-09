"""Polite HTTP for free sources: identify ourselves, never hammer, reuse what we already have.

* One identifying User-Agent with contact (MET Norway and Wikimedia require it; others appreciate it).
* Per-host minimum interval between requests (sequential by design: free APIs ask for no parallelism).
* Disk cache keyed by URL: honours Expires / max-age, and revalidates with ETag / Last-Modified
  (a 304 costs the source almost nothing and costs us no parsing).
* Exponential backoff with jitter on 429 / 5xx / network errors, honouring Retry-After.
* `first_ok()` — try sources in order and fall back to the next one when a source is down.
No proxies, no UA rotation, no token tricks: if a source says stop, we stop and serve the last good data.
"""
from __future__ import annotations

import email.utils
import hashlib
import json
import logging
import random
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable

import httpx

log = logging.getLogger(__name__)

UA = "traffic.mbar.vn/1.1 (+https://traffic.mbar.vn/about; data@mbar.vn)"
CACHE_DIR = Path("raw/http_cache")
MIN_INTERVAL = {  # seconds between requests to the same host
    "api.met.no": 1.0, "power.larc.nasa.gov": 2.0, "wikimedia.org": 0.2, "en.wikipedia.org": 0.5,
    "api.gdeltproject.org": 10.0, "www.cbr.ru": 1.0, "default": 1.0,
}
_last: dict[str, float] = {}
_lock = threading.Lock()


class SourceDown(Exception):
    pass


class SourceBusy(SourceDown):
    """The source is alive but rate-limiting us (429) or momentarily unavailable (503).
    Retrying later works; retrying now does not. Callers may treat it as «try again next run»."""


def _wait(host: str):
    gap = MIN_INTERVAL.get(host, MIN_INTERVAL["default"])
    with _lock:
        now = time.monotonic()
        t = _last.get(host, 0.0) + gap - now
        if t > 0:
            time.sleep(t)
        _last[host] = time.monotonic()


def _key(url: str, params: dict | None) -> Path:
    h = hashlib.sha1((url + json.dumps(params or {}, sort_keys=True)).encode()).hexdigest()
    return CACHE_DIR / h[:2] / h


def _fresh_until(headers: httpx.Headers, default_ttl: int) -> float:
    cc = headers.get("cache-control", "")
    m = re.search(r"max-age=(\d+)", cc)
    if m:
        return time.time() + int(m.group(1))
    if headers.get("expires"):
        try:
            return email.utils.parsedate_to_datetime(headers["expires"]).timestamp()
        except Exception:
            pass
    return time.time() + default_ttl


def get(url: str, params: dict | None = None, ttl: int = 3600, retries: int = 4, timeout: float = 40,
        as_text: bool = False, encoding: str | None = None) -> Any:
    """GET with cache + revalidation + backoff. Returns parsed JSON (or text)."""
    path = _key(url, params)
    meta_p, body_p = path.with_suffix(".meta"), path.with_suffix(".body")
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else None
    if meta and meta["fresh_until"] > time.time() and body_p.exists():
        return _decode(body_p.read_bytes(), as_text, encoding)
    host = httpx.URL(url).host
    headers = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    if meta:
        if meta.get("etag"):
            headers["If-None-Match"] = meta["etag"]
        if meta.get("last_modified"):
            headers["If-Modified-Since"] = meta["last_modified"]
    delay = 2.0
    for attempt in range(retries + 1):
        _wait(host)
        try:
            r = httpx.get(url, params=params, headers=headers, timeout=timeout, follow_redirects=True)
        except httpx.HTTPError as e:
            err: Exception = e
        else:
            if r.status_code == 304 and body_p.exists():
                meta["fresh_until"] = _fresh_until(r.headers, ttl)
                meta_p.write_text(json.dumps(meta))
                return _decode(body_p.read_bytes(), as_text, encoding)
            if r.status_code < 400:
                path.parent.mkdir(parents=True, exist_ok=True)
                body_p.write_bytes(r.content)
                meta_p.write_text(json.dumps({"etag": r.headers.get("etag"), "last_modified": r.headers.get("last-modified"),
                                              "fresh_until": _fresh_until(r.headers, ttl), "url": str(r.url)}))
                return _decode(r.content, as_text, encoding)
            if r.status_code in (400, 401, 403, 404):
                raise SourceDown(f"{host}: HTTP {r.status_code}")  # retrying will not help
            busy = r.status_code in (429, 503)
            err = (SourceBusy if busy else SourceDown)(f"{host}: HTTP {r.status_code}")
            ra = r.headers.get("retry-after")
            if ra and ra.isdigit():
                delay = max(delay, min(int(ra), 300))
            elif busy:
                delay = max(delay, 15.0)  # no Retry-After: back off properly instead of hammering
        if attempt < retries:
            time.sleep(delay + random.uniform(0, delay / 2))
            delay = min(delay * 2, 120)
    if body_p.exists():  # stale but usable: better than nothing, UI shows the age
        log.warning("%s unreachable (%s), serving stale cache", host, err)
        return _decode(body_p.read_bytes(), as_text, encoding)
    raise err if isinstance(err, SourceDown) else SourceDown(str(err))


def _decode(b: bytes, as_text: bool, encoding: str | None):
    if as_text:
        return b.decode(encoding or "utf-8", errors="replace")
    return json.loads(b)


def first_ok(*calls: Callable[[], Any]) -> Any:
    """Fallback chain: return the first source that answers."""
    last: Exception | None = None
    for c in calls:
        try:
            return c()
        except Exception as e:  # noqa: BLE001
            last = e
            log.warning("source failed, falling back: %s", e)
    raise SourceDown(f"all sources failed: {last}")
