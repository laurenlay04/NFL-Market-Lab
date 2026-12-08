"""Pull public Kalshi market data (no API key needed) into SQLite.

Usage:
  python -m nfl_market.collect.kalshi_pull --find nfl            # search series by keyword
  python -m nfl_market.collect.kalshi_pull --series KXNFLGAME    # snapshot all markets in a series
Run it on a schedule (cron / GitHub Actions) to build a price history.
"""
import argparse, json, time
from datetime import datetime, timezone

import requests
from nfl_market.db import connect

BASE = "https://external-api.kalshi.com/trade-api/v2"


def get(path, **params):
    for attempt in range(4):
        r = requests.get(f"{BASE}{path}", params=params, timeout=30)
        if r.status_code == 429:           # rate limited -> back off
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Too many retries")


def to_prob(v):
    """Kalshi has returned prices in cents (1-99) or dollar strings; normalize to 0-1."""
    if v is None:
        return None
    v = float(v)
    return v / 100 if v > 1 else v


def pick(m, *names):
    for n in names:
        if m.get(n) is not None:
            return m[n]
    return None


def find_series(keyword):
    data = get("/series")
    kw = keyword.lower()
    for s in data.get("series", []):
        blob = json.dumps(s).lower()
        if kw in blob:
            print(s.get("ticker"), "|", s.get("title"))


def pull_series(series_ticker, status=None, skip_unchanged=False):
    """Snapshot every market in a series. status='open' asks Kalshi for open markets only (small and quick).
    skip_unchanged=True skips a market whose status and prices match its last saved snapshot, so frequent automatic
    pulls don't fill the database with copies. Returns the number of snapshots saved."""
    conn = connect()
    last = {}
    if skip_unchanged:
        last = {r[0]: tuple(r[1:]) for r in conn.execute(
            """SELECT s.ticker, s.status, s.yes_bid, s.yes_ask, s.last_price FROM kalshi_snapshots s
               JOIN (SELECT ticker, MAX(pulled_at) m FROM kalshi_snapshots GROUP BY ticker) x
                 ON s.ticker = x.ticker AND s.pulled_at = x.m
               WHERE s.ticker LIKE ?""", (f"{series_ticker}%",))}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cursor, n = None, 0
    while True:
        params = dict(series_ticker=series_ticker, limit=200)
        if status:
            params["status"] = status
        if cursor:
            params["cursor"] = cursor
        data = get("/markets", **params)
        for m in data.get("markets", []):
            bid, ask = to_prob(pick(m, "yes_bid", "yes_bid_dollars")), to_prob(pick(m, "yes_ask", "yes_ask_dollars"))
            lp = to_prob(pick(m, "last_price", "last_price_dollars"))
            if skip_unchanged and last.get(m.get("ticker")) == (m.get("status"), bid, ask, lp):
                continue
            conn.execute(
                """INSERT INTO kalshi_snapshots
                   (pulled_at,ticker,event_ticker,title,status,close_time,
                    yes_bid,yes_ask,last_price,volume,raw_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (now, m.get("ticker"), m.get("event_ticker"), m.get("title"),
                 m.get("status"), m.get("close_time"),
                 bid, ask, lp,
                 pick(m, "volume", "volume_fp"), json.dumps(m)))
            n += 1
        cursor = data.get("cursor")
        if not cursor:
            break
    conn.commit()
    print(f"Saved {n} market snapshots for {series_ticker} at {now}")
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--find")
    ap.add_argument("--series")
    a = ap.parse_args()
    if a.find:
        find_series(a.find)
    elif a.series:
        pull_series(a.series)
    else:
        ap.print_help()
