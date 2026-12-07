"""After a game: how fast did Kalshi catch up to the same event, and was any of the move still on the table?

For every scoring change seen in the feed we look at Kalshi's home-side price: where it sat just before, where it settled a minute
or two later, and how much of that move was already done 0, 5, 10, 20 and 40 seconds after OUR feed showed the score.
Negative times mean the market moved first, i.e. our feed is the slow one. That is a real and common result: free feeds trail the
broadcast by several seconds, and this measures it instead of assuming it.

    python -m nfl_market.live.lag                 # all logged games
    python -m nfl_market.live.lag --game "2026-12-13 HOU@WAS"
"""
import argparse

import numpy as np
import pandas as pd

from nfl_market.db import connect
from nfl_market.paths import EXPERIMENTS
from nfl_market.research.calibration import log

MIN_MOVE = 0.03                          # ignore events where the market barely moved (an extra point, say)
DELAYS = (0, 5, 10, 20, 40)


def at(ts, vals, t):
    """Last observed value at or before time t (None before the first)."""
    i = np.searchsorted(ts, t, side="right") - 1
    return vals[i] if i >= 0 else None


def events(df):
    """df: ticks of ONE game, sorted by ts, with columns ts, home_score, away_score, k_mid, wp_model. Returns one dict per scoring change."""
    df = df.sort_values("ts").reset_index(drop=True); ts = df.ts.values; k = df.k_mid.values.astype(float)
    tot = (df.home_score + df.away_score).values; out = []
    for i in range(1, len(df)):
        if tot[i] == tot[i - 1]:
            continue
        t = ts[i]; pre = df[(df.ts >= t - 30) & (df.ts < t)].k_mid.dropna(); post = df[(df.ts >= t + 60) & (df.ts <= t + 150)].k_mid.dropna()
        if len(pre) < 2 or len(post) < 2:
            continue
        before, final = float(pre.median()), float(post.median()); move = final - before
        if abs(move) < MIN_MOVE:
            continue
        kk = pd.Series(k, index=ts).dropna(); seg = kk[(kk.index >= t - 20) & (kk.index <= t + 150)]
        frac = (seg - before) / move                                       # share of the move completed; 1 = fully repriced
        reach = lambda x: (float(frac[frac >= x].index[0]) - t) if (frac >= x).any() else np.nan
        left = {f"left_{d}s": (final - (at(kk.index.values, kk.values, t + d) or before)) / move for d in DELAYS}
        wp = df.wp_model.values.astype(float); wb = np.nanmedian(wp[max(0, i - 6):i]); wa = np.nanmedian(wp[i + 1:i + 8]) if i + 1 < len(df) else np.nan
        out.append({"t": float(t), "score": f"{int(df.away_score[i])}-{int(df.home_score[i])}", "move": move, "before": before, "final": final,
                    "model_move": float(wa - wb) if not np.isnan(wa - wb) else np.nan, "t50": reach(0.5), "t90": reach(0.9), **left})
    return out


def summarize(ev):
    if not ev:
        return None
    d = pd.DataFrame(ev); s = {"events": len(d), "median_t50": float(d.t50.median()), "median_t90": float(d.t90.median())}
    for k in DELAYS:
        s[f"median_left_{k}s"] = float(d[f"left_{k}s"].median())
    return s


def run(game=None):
    conn = connect()
    games = [r[0] for r in conn.execute("SELECT DISTINCT game FROM live_ticks ORDER BY game")]
    games = [g for g in games if not game or g == game]
    allev, per = [], {}
    for g in games:
        df = pd.read_sql_query("SELECT * FROM live_ticks WHERE game=? ORDER BY ts", conn, params=(g,))
        ev = events(df); per[g] = (len(df), ev); allev += ev
    if not games:
        print("No logged games yet. Run: python -m nfl_market.live.logger during a game."); return None
    S = summarize(allev)
    lines = [f"{len(games)} game(s), {sum(n for n, _ in per.values())} ticks, {len(allev)} scoring events where Kalshi moved at least {MIN_MOVE*100:.0f} points.", ""]
    for g, (n, ev) in per.items():
        lines.append(f"- {g}: {n} ticks, {len(ev)} events")
    if S:
        lines += ["", f"Median time for Kalshi to cover half the move, measured from when our feed showed the score: {S['median_t50']:+.0f}s; 90%: {S['median_t90']:+.0f}s "
                      "(negative = the market moved before our feed did).", "", "Share of the move still left after our feed shows the score:",
                  "| After | 0s | 5s | 10s | 20s | 40s |", "|---|---|---|---|---|---|",
                  "| Median left | " + " | ".join(f"{S[f'median_left_{k}s']:.0%}" for k in DELAYS) + " |"]
    log(EXPERIMENTS / "LOG.md", "Live repricing lag", lines); print("\n".join(lines)); return S


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--game"); run(ap.parse_args().game)
