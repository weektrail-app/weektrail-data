#!/usr/bin/env python3
"""Append new daily SPY / QQQ closes to benchmarks/spy.csv and benchmarks/qqq.csv.

Output format (unchanged): Date,Open,High,Low,Close,Volume with YYYY-MM-DD dates,
unadjusted Close, LF line endings, UTF-8 without BOM.

Rules:
- Existing rows are never rewritten; only trading days after the last stored date are appended.
- A bar is appended only if it is a completed session: its New York date is before today (NY),
  or it is today and the regular session has ended plus a 30-minute buffer.
- Rows with a missing/non-positive close, a weekend date, or a date that is not after the last
  stored date are skipped.
- Primary source: Yahoo Finance chart API (query1, then query2).
  Fallback: Nasdaq historical API.
- If a symbol cannot be fetched, or the result would fail validation, nothing is written for it
  and the script exits non-zero so the failure is visible.
"""
import csv
import datetime as dt
import io
import json
import os
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
HEADER = ["Date", "Open", "High", "Low", "Close", "Volume"]
FILES = {"SPY": "benchmarks/spy.csv", "QQQ": "benchmarks/qqq.csv"}
UA = "Mozilla/5.0 (compatible; weektrail-benchmark-updater)"


def http_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fmt_price(x):
    s = f"{float(x):.4f}".rstrip("0").rstrip(".")
    return s


def from_yahoo(symbol, start, end):
    p1 = int(dt.datetime.combine(start, dt.time(0), NY).timestamp())
    p2 = int(dt.datetime.combine(end + dt.timedelta(days=1), dt.time(0), NY).timestamp())
    last_err = None
    for host in ("query1", "query2"):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
               f"?period1={p1}&period2={p2}&interval=1d&events=div%2Csplit")
        try:
            data = http_json(url)
            res = data["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            rows = []
            for i, t in enumerate(res.get("timestamp") or []):
                o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
                if c is None:
                    continue
                d = dt.datetime.fromtimestamp(t, NY).date()
                rows.append((d, o, h, l, c, v))
            if rows:
                return rows, f"yahoo:{host}"
            last_err = "empty result"
        except Exception as e:  # noqa: BLE001
            last_err = e
        time.sleep(2)
    raise RuntimeError(f"yahoo failed: {last_err}")


def num(s):
    return float(str(s).replace("$", "").replace(",", "").strip())


def from_nasdaq(symbol, start, end):
    url = (f"https://api.nasdaq.com/api/quote/{symbol}/historical?assetclass=etf"
           f"&fromdate={start.isoformat()}&todate={end.isoformat()}&limit=9999")
    data = http_json(url)
    rows = []
    for r in data["data"]["tradesTable"]["rows"]:
        m, d, y = r["date"].split("/")
        rows.append((dt.date(int(y), int(m), int(d)), num(r["open"]), num(r["high"]),
                     num(r["low"]), num(r["close"]), int(num(r["volume"]))))
    if not rows:
        raise RuntimeError("nasdaq returned no rows")
    return rows, "nasdaq"


def session_complete(d, now_ny):
    if d < now_ny.date():
        return True
    if d > now_ny.date():
        return False
    return now_ny.time() >= dt.time(16, 30)


def read_existing(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != HEADER:
        raise RuntimeError(f"{path}: unexpected header {rows[0] if rows else None}")
    return rows[1:]


def validate(path, rows):
    prev = None
    for r in rows:
        if len(r) != 6:
            raise RuntimeError(f"{path}: bad column count {r}")
        d = dt.date.fromisoformat(r[0])
        if d.weekday() >= 5:
            raise RuntimeError(f"{path}: weekend row {r[0]}")
        if prev is not None and d <= prev:
            raise RuntimeError(f"{path}: dates not strictly increasing at {r[0]}")
        if float(r[4]) <= 0:
            raise RuntimeError(f"{path}: non-positive close {r}")
        prev = d


def update(symbol, path, now_ny):
    existing = read_existing(path)
    validate(path, existing)
    last = dt.date.fromisoformat(existing[-1][0])
    start = last - dt.timedelta(days=7)
    end = now_ny.date()
    errors = []
    fetched = None
    for fn in (from_yahoo, from_nasdaq):
        try:
            fetched = fn(symbol, start, end)
            break
        except Exception as e:  # noqa: BLE001
            errors.append(str(e))
    if fetched is None:
        raise RuntimeError(f"{symbol}: all sources failed: {errors}")
    rows, source = fetched

    # Sanity: overlapping closes from the source should match stored closes.
    stored = {r[0]: float(r[4]) for r in existing}
    mismatch = [r[0].isoformat() for r in rows
                if r[0].isoformat() in stored and abs(stored[r[0].isoformat()] - float(r[4])) > 0.02]
    if mismatch:
        print(f"::warning::{symbol}: source closes differ from stored closes on {mismatch[:5]}")

    new = {}
    for d, o, h, l, c, v in rows:
        if d <= last or d.weekday() >= 5 or c is None or float(c) <= 0:
            continue
        if not session_complete(d, now_ny):
            continue
        new[d] = [d.isoformat(),
                  fmt_price(o) if o is not None else "",
                  fmt_price(h) if h is not None else "",
                  fmt_price(l) if l is not None else "",
                  fmt_price(c),
                  str(int(v)) if v is not None else ""]
    if not new:
        print(f"{symbol}: up to date (last {last}, source {source})")
        return False
    merged = existing + [new[d] for d in sorted(new)]
    validate(path, merged)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(merged)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(buf.getvalue())
    print(f"{symbol}: appended {len(new)} row(s) from {source}; last {merged[-1][0]}")
    return True


def main():
    now_ny = dt.datetime.now(NY)
    changed = False
    failed = False
    for symbol, path in FILES.items():
        try:
            changed = update(symbol, path, now_ny) or changed
        except Exception as e:  # noqa: BLE001
            failed = True
            print(f"::error::{e}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
