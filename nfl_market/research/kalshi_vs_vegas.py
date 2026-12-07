"""Kalshi against the Vegas moneyline on the SAME games: who is sharper, and does a disagreement pay?

Uses `market_vs_outcome` (built by `python -m nfl_market.build_dataset`): Kalshi's last pre-kickoff price, the de-vigged Vegas
probability, the result, and the Kalshi ask for each side. Three questions:

  1. Accuracy: Brier and log loss for each, with a paired bootstrap interval on the difference.
  2. Who is right when they disagree? Fit  logit(true) = a + b*logit(Vegas) + c*(logit(Kalshi) - logit(Vegas)).
         c near 0: the Vegas number already contains everything; Kalshi's difference is noise.
         c near 1: Kalshi's difference is real information. 95% bootstrap interval on c.
  3. Does it pay? Whenever the two differ by at least THRESHOLD points, buy the side Kalshi sells cheaper than Vegas implies,
     at the ask, after fees. Return per dollar with a bootstrap interval.

    python -m nfl_market.research.kalshi_vs_vegas
"""
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from nfl_market.paths import EXPERIMENTS
from nfl_market.research.calibration import FEE_RATE, log
from nfl_market.research.hypothesis_lab import log_loss, paired_boot

THRESHOLD = 0.03
lg = lambda p: np.log(np.clip(p, .02, .98) / (1 - np.clip(p, .02, .98)))


def accuracy(d, rng):
    y, k, v = d.home_win.values.astype(float), d.market_home_prob.values, d.vegas_home_prob.values
    out = {"n": len(d), "brier_kalshi": float(np.mean((k - y) ** 2)), "brier_vegas": float(np.mean((v - y) ** 2)),
           "ll_kalshi": float(log_loss(k, y).mean()), "ll_vegas": float(log_loss(v, y).mean())}
    g, lo, hi, p = paired_boot(log_loss(v, y) - log_loss(k, y), rng)          # > 0: Kalshi better
    out.update(kalshi_gain=g, kalshi_gain_lo=lo, kalshi_gain_hi=hi, kalshi_gain_p=p)
    return out


def disagreement_weight(d, B=1000, seed=0):
    y = d.home_win.values.astype(float); lv = lg(d.vegas_home_prob.values); diff = lg(d.market_home_prob.values) - lv

    def fit(i):
        m = LogisticRegression(C=1e12, max_iter=500).fit(np.column_stack([lv[i], diff[i]]), y[i])
        return m.coef_[0][1]
    idx = np.arange(len(y)); c = fit(idx); rng = np.random.default_rng(seed)
    bs = [fit(rng.integers(0, len(y), len(y))) for _ in range(B)]
    return {"c": float(c), "c_lo": float(np.percentile(bs, 2.5)), "c_hi": float(np.percentile(bs, 97.5)),
            "mean_abs_gap_pts": float(np.abs(d.market_home_prob - d.vegas_home_prob).mean() * 100)}


def trade_when_different(d, threshold=THRESHOLD, B=2000, seed=0):
    k, v, y = d.market_home_prob.values, d.vegas_home_prob.values, d.home_win.values.astype(float)
    ha = d.home_ask.fillna(d.market_home_prob).values; aa = d.away_ask.fillna(1 - d.market_home_prob).values
    buy_home = k < v - threshold; buy_away = k > v + threshold
    price = np.where(buy_home, ha, aa)[buy_home | buy_away]; won = np.where(buy_home, y, 1 - y)[buy_home | buy_away]
    if len(price) < 5:
        return None
    cost = price + FEE_RATE * price * (1 - price); profit = won - cost
    rng = np.random.default_rng(seed); n = len(price)
    boots = [profit[i].sum() / cost[i].sum() for i in (rng.integers(0, n, n) for _ in range(B))]
    return {"n_trades": n, "win_rate": float(won.mean()), "avg_price": float(price.mean()), "roi_pct": float(profit.sum() / cost.sum() * 100),
            "roi_lo95": float(np.percentile(boots, 2.5) * 100), "roi_hi95": float(np.percentile(boots, 97.5) * 100)}


def run():
    from nfl_market.db import connect
    d = pd.read_sql_query("SELECT * FROM market_vs_outcome WHERE home_win IS NOT NULL AND vegas_home_prob IS NOT NULL", connect())
    if len(d) < 30:
        sys.exit(f"Only {len(d)} games have Kalshi, Vegas and a result. Run the data pulls and `python -m nfl_market.build_dataset` first.")
    rng = np.random.default_rng(0)
    a, w, t = accuracy(d, rng), disagreement_weight(d), trade_when_different(d)
    better = "Kalshi" if a["brier_kalshi"] < a["brier_vegas"] else "Vegas"
    lines = [f"{a['n']} games with both prices and a result. Small sample: trust the intervals, not the point estimates.\n",
             "| | Kalshi | Vegas |", "|---|---|---|", f"| Brier | {a['brier_kalshi']:.4f} | {a['brier_vegas']:.4f} |", f"| Log loss | {a['ll_kalshi']:.4f} | {a['ll_vegas']:.4f} |",
             "", f"{better} scores better, but the paired difference in log loss (Kalshi minus Vegas, positive = Kalshi better) is {a['kalshi_gain']:+.4f} "
             f"[{a['kalshi_gain_lo']:+.4f}, {a['kalshi_gain_hi']:+.4f}], p = {a['kalshi_gain_p']:.2f}.", "",
             f"Average gap between the two prices: {w['mean_abs_gap_pts']:.1f} points. Weight on Kalshi's disagreement c = **{w['c']:.2f}** "
             f"(95% {w['c_lo']:.2f} to {w['c_hi']:.2f}); 0 means Vegas is right, 1 means Kalshi is."]
    lines += ["", f"Buying the cheaper side whenever the gap is {THRESHOLD * 100:.0f}+ points: " + (
        f"{t['n_trades']} trades, {t['win_rate']:.0%} won at an average price of {t['avg_price']:.0%}, return {t['roi_pct']:+.1f}% "
        f"(95% {t['roi_lo95']:+.1f}% to {t['roi_hi95']:+.1f}%) after fees." if t else "too few trades to measure.")]
    EXPERIMENTS.mkdir(exist_ok=True); log(EXPERIMENTS / "LOG.md", "Kalshi vs Vegas", lines)
    print("\n".join(lines))


if __name__ == "__main__":
    run()
