"""Favorite-longshot test: are low prices too high and high prices too low?

Long-standing finding in betting markets: longshots win less often than their prices say and heavy favorites win a bit
more. This checks it two ways, with intervals so a wiggle is not mistaken for a pattern.

  1. Price buckets: for every price range, how often did that side actually win? (95% Wilson interval)
  2. Calibration slope b from  logit(true chance) = a + b * logit(price)  on one row per game (home side).
         b > 1: true chances are MORE extreme than prices  -> longshots overpriced (the classic bias)
         b < 1: true chances are LESS extreme than prices  -> favorites overpriced (reverse bias)
         b = 1 and a = 0: prices are honest. 95% interval by bootstrap over games.
  3. Kalshi only: return per dollar when buying each bucket at the ask, after fees. This is the number that matters.

    python -m nfl_market.research.calibration vegas     # 2006-2025 Vegas moneylines (de-vigged); not tradable, shows the bias
    python -m nfl_market.research.calibration kalshi    # your own Kalshi pre-kickoff prices from nfl_market.db
"""
import math
import sys
from datetime import date

import numpy as np
import pandas as pd

from nfl_market.paths import EXPERIMENTS

EDGES = [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0]
FEE_RATE = 0.07


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def both_sides(p_home, y_home):
    """Two rows per game (each side's price and result)."""
    p = np.concatenate([p_home, 1 - p_home]); y = np.concatenate([y_home, 1 - y_home])
    return p, y


def bucket_table(p, y, edges=EDGES):
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        n = int(m.sum())
        if not n:
            continue
        k = int(y[m].sum()); a, b = wilson(k, n)
        rows.append({"price_range": f"{lo:.0%}-{hi:.0%}", "n": n, "avg_price": p[m].mean(), "actual": k / n,
                     "gap_pts": (k / n - p[m].mean()) * 100, "lo95": a, "hi95": b,
                     "price_inside_interval": bool(a <= p[m].mean() <= b)})
    return pd.DataFrame(rows)


def _fit_slope(x, y):
    """Logistic regression y ~ a + b*x by Newton steps (no dependency on scikit-learn settings)."""
    X = np.column_stack([np.ones_like(x), x]); beta = np.array([0.0, 1.0])
    for _ in range(25):
        z = np.clip(X @ beta, -30, 30); mu = 1 / (1 + np.exp(-z)); W = mu * (1 - mu) + 1e-9
        step = np.linalg.solve(X.T @ (X * W[:, None]) + 1e-9 * np.eye(2), X.T @ (y - mu))
        beta = beta + step
        if np.abs(step).max() < 1e-9:
            break
    return beta


def slope_test(p_home, y_home, B=2000, seed=0):
    p = np.clip(p_home, 0.02, 0.98); x = np.log(p / (1 - p)); y = y_home.astype(float)
    a, b = _fit_slope(x, y)
    rng = np.random.default_rng(seed); n = len(y); bs = []
    for _ in range(B):
        i = rng.integers(0, n, n); bs.append(_fit_slope(x[i], y[i]))
    bs = np.array(bs)
    return {"n_games": n, "intercept": a, "slope": b, "slope_lo95": np.percentile(bs[:, 1], 2.5), "slope_hi95": np.percentile(bs[:, 1], 97.5),
            "intercept_lo95": np.percentile(bs[:, 0], 2.5), "intercept_hi95": np.percentile(bs[:, 0], 97.5)}


def verdict(r):
    if r["slope_lo95"] <= 1 <= r["slope_hi95"] and r["intercept_lo95"] <= 0 <= r["intercept_hi95"]:
        return "Prices are consistent with honest (slope 1, intercept 0)."
    if r["slope_lo95"] > 1:
        return "Longshots look overpriced (slope above 1)."
    if r["slope_hi95"] < 1:
        return "Favorites look overpriced (slope below 1)."
    return "Home side is mispriced on average (intercept differs from 0)."


def kalshi_roi(asks, y, B=2000, seed=0, edges=EDGES):
    """Profit per $1 spent buying each bucket at the ask, fees included (fee = 0.07 * P * (1-P) per contract)."""
    fee = FEE_RATE * asks * (1 - asks); cost = asks + fee; profit = y - cost
    rng = np.random.default_rng(seed); rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (asks >= lo) & (asks < hi if hi < 1 else asks <= hi); n = int(m.sum())
        if n < 5:
            continue
        pr, co = profit[m], cost[m]
        boots = [pr[i].sum() / co[i].sum() for i in (rng.integers(0, n, n) for _ in range(B))]
        rows.append({"ask_range": f"{lo:.0%}-{hi:.0%}", "n": n, "avg_ask": asks[m].mean(), "win_rate": y[m].mean(),
                     "roi_pct": pr.sum() / co.sum() * 100, "roi_lo95": np.percentile(boots, 2.5) * 100, "roi_hi95": np.percentile(boots, 97.5) * 100})
    return pd.DataFrame(rows)


def load_vegas():
    import nflreadpy as nfl
    s = nfl.load_schedules(list(range(1999, 2026))).to_pandas()
    s = s[(s.game_type == "REG") & s.home_score.notna() & s.home_moneyline.notna() & s.away_moneyline.notna() & (s.home_score != s.away_score)].copy()
    dec = lambda ml: np.where(ml < 0, -ml / (-ml + 100), 100 / (ml + 100))
    ih, ia = dec(s.home_moneyline.values.astype(float)), dec(s.away_moneyline.values.astype(float))
    return (ih / (ih + ia)), (s.home_score > s.away_score).values.astype(float), s.season.values


def load_kalshi():
    from nfl_market.db import connect
    d = pd.read_sql_query("SELECT market_home_prob, home_ask, away_ask, home_win FROM market_vs_outcome WHERE home_win IS NOT NULL", connect())
    return d


def log(path, title, lines):
    first = not path.exists()
    with open(path, "a") as f:
        if first:
            f.write("# Experiment log\n\nEvery run is appended here, including the null results.\n")
        f.write(f"\n## {title} ({date.today()})\n\n" + "\n".join(lines) + "\n")


def run_vegas():
    p, y, seasons = load_vegas()
    tab = bucket_table(*both_sides(p, y)); res = slope_test(p, y)
    EXPERIMENTS.mkdir(exist_ok=True); tab.to_csv(EXPERIMENTS / "calibration_vegas.csv", index=False)
    lines = [f"Vegas moneylines (vig removed), {len(p)} regular-season games, {seasons.min()}-{seasons.max()}. Both sides of every game counted in the buckets.\n",
             "| Price range | Sides | Avg price | Actually won | Gap (pts) | 95% interval |", "|---|---|---|---|---|---|"]
    lines += [f"| {r.price_range} | {r.n} | {r.avg_price:.1%} | {r.actual:.1%} | {r.gap_pts:+.1f} | {r.lo95:.1%} to {r.hi95:.1%} |" for r in tab.itertuples()]
    lines += ["", f"Slope **{res['slope']:.3f}** (95% {res['slope_lo95']:.3f} to {res['slope_hi95']:.3f}), intercept {res['intercept']:+.3f} "
              f"({res['intercept_lo95']:+.3f} to {res['intercept_hi95']:+.3f}). {verdict(res)}",
              "", "These are de-vigged fair prices, not prices you can trade at, so this shows whether the bias exists, not whether it pays."]
    log(EXPERIMENTS / "LOG.md", "Favorite-longshot test, Vegas history", lines)
    print("\n".join(lines))


def run_kalshi():
    d = load_kalshi()
    if len(d) < 30:
        sys.exit(f"Only {len(d)} Kalshi games with results; run the data pull and `python -m nfl_market.build_dataset` first.")
    y = d.home_win.values.astype(float)
    res = slope_test(d.market_home_prob.values, y)
    asks = np.concatenate([d.home_ask.fillna(d.market_home_prob).values, d.away_ask.fillna(1 - d.market_home_prob).values]); ys = np.concatenate([y, 1 - y])
    roi = kalshi_roi(asks, ys)
    EXPERIMENTS.mkdir(exist_ok=True); roi.to_csv(EXPERIMENTS / "calibration_kalshi_roi.csv", index=False)
    lines = [f"Kalshi pre-kickoff prices, {len(d)} games. Small sample: read intervals, not point estimates.\n",
             f"Slope {res['slope']:.3f} (95% {res['slope_lo95']:.3f} to {res['slope_hi95']:.3f}), intercept {res['intercept']:+.3f}. {verdict(res)}", "",
             "Buying each side at the ask, fees included:\n", "| Ask range | Contracts | Avg ask | Win rate | Return | 95% interval |", "|---|---|---|---|---|---|"]
    lines += [f"| {r.ask_range} | {r.n} | {r.avg_ask:.0%} | {r.win_rate:.0%} | {r.roi_pct:+.1f}% | {r.roi_lo95:+.1f}% to {r.roi_hi95:+.1f}% |" for r in roi.itertuples()]
    log(EXPERIMENTS / "LOG.md", "Favorite-longshot test, Kalshi", lines)
    print("\n".join(lines))


if __name__ == "__main__":
    {"vegas": run_vegas, "kalshi": run_kalshi}.get(sys.argv[1] if len(sys.argv) > 1 else "vegas", run_vegas)()
