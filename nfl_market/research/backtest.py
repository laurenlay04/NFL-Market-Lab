"""Strategy backtester, paper only: replay rules against 10 seasons of closing moneylines, vig included.

Every rule uses only out-of-sample predictions (the walk-forward file from model_shootout.py) and the closing price, and every
bet pays the book's real price, so the vig is charged on every ticket. For context each rule is also shown at the FAIR price
(vig removed) to see how much of any result is the price versus the idea.

Reported per rule: bets, win rate, return per unit staked with a bootstrap interval, a Sharpe-style ratio, worst drawdown (in
units), and a luck check: how often random bets of the same count and the same price type did as well. Bankroll rules also get
a growth curve with fractional-Kelly sizing.

    python -m nfl_market.research.model_shootout   # makes the predictions file first
    python -m nfl_market.research.backtest          # writes experiments/backtest.json, appends to LOG.md
"""
import json

import numpy as np
import pandas as pd

from nfl_market.paths import EXPERIMENTS
from nfl_market.research.calibration import log

THRESHOLD = 0.03            # model must differ from the de-vigged market by 3 points
KELLY_FRACTION = 0.25
SEED, BOOT, NULL = 0, 2000, 1000


def win_profit(ml):
    """Profit per 1 unit staked if the bet wins, from an American moneyline."""
    ml = np.asarray(ml, dtype=float)
    return np.where(ml > 0, ml / 100, 100 / np.abs(ml))


def load(path=None):
    P = pd.read_csv(path or EXPERIMENTS / "shootout_predictions.csv")
    P = P[(P.home_moneyline.abs() >= 100) & (P.away_moneyline.abs() >= 100)].sort_values(["gameday", "game_id"]).reset_index(drop=True)
    P["win_home"] = win_profit(P.home_moneyline); P["win_away"] = win_profit(P.away_moneyline)
    return P


def bets_from(P, side_home, mask, fair=False):
    """Turn a boolean 'bet this game' mask and a 'bet the home side' boolean into per-bet outcomes."""
    side_home = np.asarray(side_home, bool); mask = np.asarray(mask, bool)
    idx = np.where(mask)[0]
    home = side_home[idx]; y = P.y.values[idx]
    won = np.where(home, y == 1, y == 0)
    price = np.where(home, P.mkt.values[idx], 1 - P.mkt.values[idx])           # de-vigged chance the bet side is priced at
    gain = np.where(home, P.win_home.values[idx], P.win_away.values[idx])
    if fair:
        gain = (1 - price) / price                                                # fair odds: no vig
    profit = np.where(won, gain, -1.0)
    return pd.DataFrame({"i": idx, "season": P.season.values[idx], "gameday": P.gameday.values[idx], "won": won, "profit": profit,
                         "price": price, "p_side": np.where(home, 1.0, 0.0)})


def summarize(b, rng):
    n = len(b)
    if n < 20:
        return None
    pr = b.profit.values; mean = pr.mean(); sd = pr.std(ddof=1)
    idx = rng.integers(0, n, size=(BOOT, n)); boots = pr[idx].mean(axis=1)
    per_season = n / b.season.nunique()
    eq = np.cumsum(pr); dd = float((np.maximum.accumulate(eq) - eq).max())
    return {"bets": n, "win_rate": float(b.won.mean()), "avg_price": float(b.price.mean()), "roi_pct": float(mean * 100),
            "roi_lo": float(np.percentile(boots, 2.5) * 100), "roi_hi": float(np.percentile(boots, 97.5) * 100),
            "sharpe": float(mean / sd * np.sqrt(per_season)) if sd > 0 else 0.0, "max_drawdown_units": dd,
            "units": float(pr.sum()), "worst_season_units": float(b.groupby("season").profit.sum().min()),
            "best_season_units": float(b.groupby("season").profit.sum().max())}


def luck_check(P, b, rng):
    """Share of random bet sets (same number of bets, random games, random side) that earned at least as much per unit."""
    n = len(b); real = b.profit.mean(); better = 0
    for _ in range(NULL):
        g = rng.choice(len(P), size=n, replace=False)
        home = rng.random(n) < 0.5
        y = P.y.values[g]; won = np.where(home, y == 1, y == 0)
        gain = np.where(home, P.win_home.values[g], P.win_away.values[g])
        better += np.where(won, gain, -1.0).mean() >= real
    return better / NULL


def kelly_curve(P, side_home, mask, p_model, fraction=KELLY_FRACTION):
    """Bankroll path betting a fraction of Kelly on each qualifying game (never more than 5% of bankroll)."""
    bank, path = 1.0, [1.0]
    for i in np.where(mask)[0]:
        home = bool(side_home[i]); p = p_model[i] if home else 1 - p_model[i]
        g = P.win_home.values[i] if home else P.win_away.values[i]
        f = max(0.0, min(0.05, fraction * (p * g - (1 - p)) / g))
        won = (P.y.values[i] == 1) if home else (P.y.values[i] == 0)
        bank *= 1 + f * (g if won else -1.0)
        path.append(bank)
    return np.array(path)


def downsample(a, k=160):
    a = np.asarray(a, float)
    if len(a) <= k:
        return a.round(3).tolist()
    return a[np.linspace(0, len(a) - 1, k).astype(int)].round(3).tolist()


def strategies(P):
    mkt = P.mkt.values
    out = []
    for m in ("current", "ridge", "gbm", "blend"):
        p = P[f"p_{m}"].values
        ok = ~np.isnan(p)
        edge = np.where(ok, p - mkt, 0)
        out.append((f"Model edge: {m}", f"Bet the side the {m} model likes by {THRESHOLD*100:.0f}+ points over the price.",
                    edge > 0, (np.abs(edge) >= THRESHOLD) & ok, p))
    fav = mkt >= 0.5
    out.append(("Favorites 60-80%", "Back the favorite when it is priced between 60% and 80%.", fav, (np.maximum(mkt, 1 - mkt) >= .6) & (np.maximum(mkt, 1 - mkt) <= .8), None))
    out.append(("Longshots under 30%", "Back every underdog priced below 30% (the favorite-longshot idea in reverse).", ~fav, np.minimum(mkt, 1 - mkt) < .3, None))
    out.append(("Every home team", "Back the home team in every game.", np.ones(len(P), bool), np.ones(len(P), bool), None))
    out.append(("Every underdog", "Back the underdog in every game.", ~fav, np.ones(len(P), bool), None))
    return out


def run():
    P = load(); rng = np.random.default_rng(SEED)
    res = []
    for name, desc, side_home, mask, p_model in strategies(P):
        b = bets_from(P, side_home, mask); bf = bets_from(P, side_home, mask, fair=True)
        s = summarize(b, rng)
        if s is None:
            continue
        sf = summarize(bf, rng)
        s["fair_roi_pct"] = sf["roi_pct"]; s["luck_share_beating"] = luck_check(P, b, rng)
        item = {"name": name, "idea": desc, **s, "equity": downsample(np.cumsum(b.profit.values)),
                "equity_fair": downsample(np.cumsum(bf.profit.values)),
                "by_season": b.groupby("season").profit.sum().round(2).to_dict()}
        if p_model is not None:
            item["kelly"] = downsample(kelly_curve(P, side_home, mask, p_model)); item["kelly_final"] = float(item["kelly"][-1])
        res.append(item)
    vig = float((1 / (P.win_home + 1) + 1 / (P.win_away + 1) - 1).mean() * 100)          # average overround
    meta = {"games": len(P), "seasons": f"{int(P.season.min())}-{int(P.season.max())}", "avg_overround_pct": vig,
            "threshold": THRESHOLD, "kelly_fraction": KELLY_FRACTION,
            "note": "Paper only. Closing moneylines with vig; out-of-sample predictions. Past results do not predict future ones."}
    json.dump({"meta": meta, "strategies": res}, open(EXPERIMENTS / "backtest.json", "w"), indent=1)
    lines = [f"{len(P)} games {meta['seasons']}, closing moneylines, flat 1-unit bets, average overround {vig:.1f}%. Predictions are walk-forward.", "",
             "| Rule | Bets | Win rate | Return per unit [95% CI] | At fair price | Sharpe | Max drawdown | Random bets did as well |", "|---|---|---|---|---|---|---|---|"]
    for r in res:
        lines.append(f"| {r['name']} | {r['bets']} | {r['win_rate']:.1%} | {r['roi_pct']:+.1f}% [{r['roi_lo']:+.1f}, {r['roi_hi']:+.1f}] | "
                     f"{r['fair_roi_pct']:+.1f}% | {r['sharpe']:+.2f} | {r['max_drawdown_units']:.0f}u | {r['luck_share_beating']:.0%} |")
    log(EXPERIMENTS / "LOG.md", "Strategy backtest", lines)
    print("\n".join(lines))
    return res


if __name__ == "__main__":
    run()
