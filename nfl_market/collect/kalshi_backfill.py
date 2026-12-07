"""Backfill hourly price history for finished Kalshi NFL game markets.

Usage: python -m nfl_market.collect.kalshi_backfill [SERIES_TICKER] [DAYS_BEFORE_CLOSE]
Defaults: KXNFLGAME, 5 days.

For each settled market already saved by kalshi_pull.py, fetch hourly
candlesticks ending at its close_time. Week 2 will pick the last candle
BEFORE kickoff as the "market price" the model is compared against.
Tries the live endpoint first, then the historical endpoint.
"""
import json, sys, time
from datetime import datetime, timedelta

import requests
from nfl_market.db import connect

BASE = "https://external-api.kalshi.com/trade-api/v2"


def get(path, **params):
    for attempt in range(4):
        r = requests.get(f"{BASE}{path}", params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Too many retries")


def val(d, key):
    """Candle fields come as {'close': '0.56'} or {'close_dollars': '0.5600'}."""
    if not isinstance(d, dict):
        return None
    for k in (f"{key}_dollars", key):
        if d.get(k) is not None:
            v = float(d[k])
            return v / 100 if v > 1 else v
    return None


def fetch_candles(series, ticker, start_ts, end_ts):
    params = dict(start_ts=start_ts, end_ts=end_ts, period_interval=60)
    data = get(f"/series/{series}/markets/{ticker}/candlesticks", **params)
    if not data or not data.get("candlesticks"):
        data = get(f"/historical/markets/{ticker}/candlesticks", **params)
    return (data or {}).get("candlesticks", [])


def main(series="KXNFLGAME", days=5):
    conn = connect()
    rows = conn.execute(
        """SELECT DISTINCT ticker, close_time FROM kalshi_snapshots
           WHERE ticker LIKE ? AND status NOT IN ('active','open','initialized')
             AND ticker NOT IN (SELECT DISTINCT ticker FROM kalshi_candles)""",
        (f"{series}%",)).fetchall()
    print(f"{len(rows)} settled markets to backfill")
    for ticker, close_time in rows:
        end = datetime.fromisoformat(close_time.replace("Z", "+00:00"))
        start = end - timedelta(days=days)
        candles = fetch_candles(series, ticker, int(start.timestamp()), int(end.timestamp()))
        for c in candles:
            conn.execute(
                "INSERT OR REPLACE INTO kalshi_candles VALUES (?,?,?,?,?,?,?)",
                (ticker, c["end_period_ts"], val(c.get("yes_bid"), "close"),
                 val(c.get("yes_ask"), "close"), val(c.get("price"), "close"),
                 c.get("volume"), json.dumps(c)))
        conn.commit()
        print(f"{ticker}: {len(candles)} candles")
        time.sleep(0.2)          # be polite to the API


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "KXNFLGAME", int(a[1]) if len(a) > 1 else 5)
