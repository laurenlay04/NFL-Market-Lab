"""Log live games: every few seconds record the feed state, this project's win probability, and Kalshi's price, side by side.

Paper research only: nothing here places an order. The point is the question it answers afterwards (live/lag.py): when something
happens on the field, how long does the market take to catch up to a model that sees the same event?

    python -m nfl_market.live.logger                  # log every game that is in progress, every 5 seconds, until they finish
    python -m nfl_market.live.logger --game HOU@PIT   # just one game
    python -m nfl_market.live.logger --once           # one poll (handy for checking it works)
"""
import argparse
import json
import time

from nfl_market.db import connect
from nfl_market.live import wp_model
from nfl_market.live.feed import games_now


def spread_for(conn, home, away, date):
    r = conn.execute("SELECT spread_line FROM nfl_games WHERE home_team=? AND away_team=? AND gameday=?", (home, away, date)).fetchone()
    return r[0] if r and r[0] is not None else None


def tick(conn, model, g, ev, spread, quote=None, now=None, keep_raw=False):
    """Compute one logged row from a parsed game state. `quote` is (bid, ask, mid) for the home side. Returns the row dict."""
    now = time.time() if now is None else now
    wp = None
    if g["secs"] is not None and g["offense"] and g["yardline_100"] is not None and spread is not None:
        wp = wp_model.predict(model, home_diff=g["home_score"] - g["away_score"], secs=g["secs"], half_secs=g["secs"] - 1800 if g["qtr"] <= 2 else g["secs"],
                              qtr=g["qtr"], off_home=int(g["offense"] == g["home"]),
                              yardline_100=g["yardline_100"], down=g["down"] or 0, ydstogo=g["ydstogo"] or 10,
                              home_to=3 if g["home_to"] is None else g["home_to"], away_to=3 if g["away_to"] is None else g["away_to"], spread=spread)
    b, a, m = quote or (None, None, None)
    row = dict(ts=now, game=f"{g['date']} {g['away']}@{g['home']}", qtr=g["qtr"], secs=g["secs"], home_score=g["home_score"], away_score=g["away_score"],
               offense=g["offense"], down=g["down"], ydstogo=g["ydstogo"], yardline_100=g["yardline_100"], spread=spread, wp_model=wp,
               k_bid=b, k_ask=a, k_mid=m, raw_json=json.dumps(ev) if keep_raw else None)
    conn.execute(f"INSERT INTO live_ticks ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))
    return row


def main():
    from nfl_market.live import kalshi_live
    ap = argparse.ArgumentParser(); ap.add_argument("--game"); ap.add_argument("--interval", type=float, default=5.0); ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    conn, model = connect(), wp_model.load(); tickers, last_score, seen_live = {}, {}, set()
    print("Logging live games. Paper research only. Ctrl-C to stop.")
    while True:
        t0 = time.time()
        try:
            games = games_now()
        except Exception as e:                                          # feed hiccup: skip this poll, never crash a three-hour session
            print("feed error:", e); games = []
        for g, ev in games:
            key = f"{g['away']}@{g['home']}"
            if a.game and a.game.upper() != key or g["state"] != "in":
                continue
            seen_live.add(key)
            if key not in tickers:
                try:
                    tickers[key] = kalshi_live.find_home_ticker(g["home"], g["away"], g["date"])
                except Exception as e:
                    print("kalshi lookup error:", e); tickers[key] = None
                print(f"{key}: Kalshi market {tickers[key] or 'not found (logging model only)'}")
            try:
                q = kalshi_live.quote(tickers[key]) if tickers[key] else None
            except Exception as e:
                print("kalshi error:", e); q = None
            score = (g["home_score"], g["away_score"])
            row = tick(conn, model, g, ev, spread_for(conn, g["home"], g["away"], g["date"]), q, keep_raw=last_score.get(key) != score)
            last_score[key] = score; conn.commit()
            print(f"{key} Q{g['qtr']} {g['secs']}s {score[1]}-{score[0]} model={row['wp_model'] and round(row['wp_model'], 3)} kalshi={row['k_mid'] and round(row['k_mid'], 3)}")
        if a.once or (seen_live and not any(g["state"] == "in" for g, _ in games)):
            break
        time.sleep(max(0.0, a.interval - (time.time() - t0)))


if __name__ == "__main__":
    main()
