"""Early-line test: does model v2 know where the Kalshi price is going before it gets there?

The closing line is the hardest number to beat; earlier prices are softer. If the model has real information, then when it
disagrees with an EARLY price, the price should drift toward the model by kickoff (positive closing line value, CLV),
and bets placed at the early ask should beat the closing price on average.

For every game with Kalshi hourly candles:
  early  = last candle at or before (kickoff - EARLY_HOURS); also a 'mid' snapshot at kickoff - 48h
  close  = last candle at or before kickoff (same rule as build_dataset)
  model  = v2_logit trained on 2010 .. season-1, fed only what was known early in the week: the EXPECTED starting QB is
           whoever started the team's previous game (the real starter is not known days ahead).

Measures:
  1. movement slope: regress (logit close - logit early) on (logit model - logit early). > 0 = the price moves toward the model.
  2. paper bets: when the model beats the early price by >= EDGE, buy that side at the early ASK. CLV = close fair price
     of that side minus what was paid; also the actual profit per contract.
  3. Brier of early price, close price, model, and model+early blend against outcomes.

2026 was unlocked once for this test on 2026-12-07 (approved; logged). The holdout is now 2027.
    python -m nfl_market.research.clv_test
"""
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nfl_market.build_dataset import kickoff_ts, mid, parse
from nfl_market.db import connect
from nfl_market.paths import EXPERIMENTS
from nfl_market.slip import order_fee
from nfl_market.research.calibration import log
from nfl_market.research.hypothesis_lab import HOLDOUT_SEASON, TRAIN_FROM

CLV_SEASON = 2026
UNLOCK_NOTE = "2026 holdout unlocked once for this test with the project owner's approval (2026-12-07); 2027 is the new clean holdout."
ORDER_SIZE = 100            # contracts per paper order, for Kalshi's rounded-up taker fee
from nfl_market.research.model_shootout import lg
from nfl_market.research.model_v2 import V2_FEATS, build_v2, context_features, qb_features

EARLY_HOURS = 96
MID_HOURS = 48
EDGES = (0.03, 0.05)


def kalshi_paths(conn, games):
    """One row per game: fair home prob (bid/ask mid, both sides normalized) and home/away asks at early, mid and close."""
    key = games.set_index(["gameday", "home_team", "away_team"])
    by_game = {}
    for (t,) in conn.execute("SELECT DISTINCT ticker FROM kalshi_candles"):
        p = parse(t)
        if not p:
            continue
        date, away, home, side = p
        if (date, home, away) not in key.index:
            continue
        g = key.loc[(date, home, away)]
        if pd.isna(g.gametime):
            continue
        by_game.setdefault(g.game_id, {"ko": kickoff_ts(date, g.gametime), "home": home})[("home" if side == home else "away")] = t
    rows = []
    for gid, v in by_game.items():
        if "home" not in v or "away" not in v:
            continue
        rec = {"game_id": gid}
        for label, hrs in (("early", EARLY_HOURS), ("mid", MID_HOURS), ("close", 0)):
            cut = v["ko"] - hrs * 3600
            got = {}
            for s in ("home", "away"):
                c = conn.execute("""SELECT end_period_ts, yes_bid_close, yes_ask_close, price_close FROM kalshi_candles
                                    WHERE ticker=? AND end_period_ts<=? ORDER BY end_period_ts DESC LIMIT 1""", (v[s], cut)).fetchone()
                got[s] = c
            if not got["home"] or not got["away"]:
                continue
            mh, ma = mid(*got["home"][1:]), mid(*got["away"][1:])
            if mh is None or ma is None or mh + ma <= 0:
                continue
            rec[f"{label}_p"] = mh / (mh + ma)
            rec[f"{label}_ask_home"] = got["home"][2] if got["home"][2] is not None else mh
            rec[f"{label}_ask_away"] = got["away"][2] if got["away"][2] is not None else ma
            rec[f"{label}_hours"] = (v["ko"] - got["home"][0]) / 3600
        rows.append(rec)
    return pd.DataFrame(rows)


def expected_starter_features(d):
    """Re-run the QB features with each team's PREVIOUS starter as this game's starter (what was known early in the week)."""
    exp = d[["game_id", "season", "home_team", "away_team"]].copy()
    last = {}
    eh, ea = [], []
    for r in d.itertuples():
        eh.append(last.get(r.home_team, r.home_qb_id)); ea.append(last.get(r.away_team, r.away_qb_id))
        if pd.notna(r.home_qb_id): last[r.home_team] = r.home_qb_id
        if pd.notna(r.away_qb_id): last[r.away_team] = r.away_qb_id
    exp["home_qb_id"], exp["away_qb_id"] = eh, ea
    return exp


def run(unlock=False):
    if CLV_SEASON >= HOLDOUT_SEASON and not unlock:
        sys.exit(f"{CLV_SEASON} is the locked holdout season. Re-run with --unlock-holdout (it is logged).")
    from nfl_market.research.model_v2 import load_stats
    season = CLV_SEASON
    d = build_v2(season)
    qb, _ = load_stats(season)
    early_qb = qb_features(expected_starter_features(d), qb)
    d["qb_val_early"] = early_qb.qb_val_diff.values
    d["qb_delta_early"] = 0.0          # early in the week the expected starter IS last game's starter, so no change signal

    reg = d[d.valid & (d.game_type == "REG")]
    tr = reg[(reg.season < season) & (reg.season >= TRAIN_FROM)]
    m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(tr[V2_FEATS], tr.y)
    te = d[(d.season == season) & (d.game_type == "REG")].copy()
    early_X = te[V2_FEATS].copy(); early_X["qb_val_diff"] = te.qb_val_early; early_X["qb_delta_diff"] = te.qb_delta_early
    te["model_early"] = m.predict_proba(early_X)[:, 1]
    te["model_known_qb"] = m.predict_proba(te[V2_FEATS])[:, 1]

    conn = connect()
    K = kalshi_paths(conn, te[["game_id", "gameday", "gametime", "home_team", "away_team"]])
    G = te.merge(K, on="game_id").dropna(subset=["early_p", "close_p"])
    G = G[G.home_margin.notna() & (G.home_margin != 0)].copy()
    G["y"] = (G.home_margin > 0).astype(float)

    # no look-ahead: the early snapshot must come after both teams' previous games (short weeks, e.g. Thanksgiving)
    ko = {r.game_id: kickoff_ts(r.gameday, r.gametime) for r in d.itertuples() if isinstance(r.gametime, str)}
    prev_ko, last = {}, {}
    for r in d.sort_values(["gameday", "gametime", "game_id"]).itertuples():
        prev_ko[r.game_id] = max(last.get(r.home_team, 0), last.get(r.away_team, 0))
        if r.game_id in ko:
            last[r.home_team] = last[r.away_team] = ko[r.game_id]
    G["early_ts"] = G.game_id.map(ko) - G.early_hours * 3600
    G["prev_end_ts"] = G.game_id.map(prev_ko) + 4 * 3600
    dropped = G[G.early_ts < G.prev_end_ts].game_id.tolist()
    G = G[G.early_ts >= G.prev_end_ts].copy()
    n = len(G)
    rng = np.random.default_rng(0)

    # 1. does the price move toward the model?
    x = (lg(G.model_early) - lg(G.early_p)).values; mv = (lg(G.close_p) - lg(G.early_p)).values
    slope = LinearRegression().fit(x[:, None], mv).coef_[0]
    bs = []
    for _ in range(2000):
        i = rng.integers(0, n, n); bs.append(LinearRegression().fit(x[i, None], mv[i]).coef_[0])
    s_lo, s_hi = np.percentile(bs, [2.5, 97.5])
    corr = np.corrcoef(x, mv)[0, 1]

    # 2. paper bets at the early ask
    fee = lambda p: np.array([order_fee(ORDER_SIZE, x) / ORDER_SIZE for x in np.asarray(p, float)])
    G["fee_home"], G["fee_away"] = fee(G.early_ask_home), fee(G.early_ask_away)
    bet_lines = []
    for e in EDGES:
        bh = G.model_early - G.early_ask_home - G.fee_home >= e            # edge must clear price AND fee
        ba = (1 - G.model_early) - G.early_ask_away - G.fee_away >= e
        paid = np.concatenate([G.early_ask_home[bh], G.early_ask_away[ba]])
        cost = paid + np.concatenate([G.fee_home[bh], G.fee_away[ba]])   # per $1-payout contract, fee included
        clv = np.concatenate([G.close_p[bh] - G.early_ask_home[bh], (1 - G.close_p[ba]) - G.early_ask_away[ba]])
        won = np.concatenate([G.y[bh], 1 - G.y[ba]])
        if len(paid) == 0:
            bet_lines.append(f"| {e:.0%} | 0 | | | |"); continue
        ret = lambda i: (won[i] - cost[i]).sum() / cost[i].sum()           # ratio computed inside every resample
        bc = [clv[rng.integers(0, len(clv), len(clv))].mean() for _ in range(2000)]
        br_ = [ret(rng.integers(0, len(cost), len(cost))) for _ in range(2000)]
        bet_lines.append(f"| {e:.0%} | {len(paid)} | {clv.mean()*100:+.1f} pts [{np.percentile(bc,2.5)*100:+.1f}, {np.percentile(bc,97.5)*100:+.1f}] | "
                         f"{(clv > 0).mean():.0%} | {ret(np.arange(len(cost))):+.1%} [{np.percentile(br_,2.5):+.1%}, {np.percentile(br_,97.5):+.1%}] |")

    # 3. accuracy
    y = G.y.values
    br = lambda p: float(np.mean((np.asarray(p) - y) ** 2))
    half = 0.5 * (G.model_early + G.early_p)
    lines = [f"**{UNLOCK_NOTE}** Corrected run: no starter-change signal in the early-week model, games whose early price predates "
             f"either team's previous game dropped ({len(dropped)}: {', '.join(dropped) or 'none'}), Kalshi taker fees included.",
             f"{n} regular-season 2026 games with Kalshi prices both {EARLY_HOURS}h before kickoff and at kickoff "
             f"(early snapshot median {G.early_hours.median():.0f}h before). Model = v2_logit trained 2010-2025, given the previous week's starter as the expected QB.", "",
             f"Price movement toward the model: slope {slope:+.3f} [{s_lo:+.3f}, {s_hi:+.3f}], correlation {corr:+.3f}. "
             "Positive with an interval above 0 = the market later moved the way the model said.", "",
             "Paper bets at the early Kalshi ask (CLV = closing fair price minus price paid, in probability points):", "",
             "| Model edge needed (after fee) | Bets | Avg CLV [95% CI] | Beat the close | Return per $ after fees [95% CI] |", "|---|---|---|---|---|", *bet_lines, "",
             "| Forecast | Brier |", "|---|---|",
             f"| Kalshi {EARLY_HOURS}h before | {br(G.early_p):.4f} |",
             *( [f"| Kalshi {MID_HOURS}h before | {br(G.mid_p.fillna(G.early_p)):.4f} |"] if "mid_p" in G else [] ),
             f"| Kalshi at kickoff | {br(G.close_p):.4f} |",
             f"| Model, early-week QB guess | {br(G.model_early):.4f} |",
             f"| Model, actual starter | {br(G.model_known_qb):.4f} |",
             f"| 50/50 model + early price | {br(half):.4f} |", "",
             f"Small sample ({n} games): an edge of a few points cannot be told apart from luck here; treat this as a first look."]
    G[["game_id", "week", "home_team", "away_team", "early_p", "mid_p", "close_p", "early_ask_home", "early_ask_away",
       "model_early", "model_known_qb", "y"]].to_csv(EXPERIMENTS / "clv_2026.csv", index=False)
    log(EXPERIMENTS / "LOG.md", "Early-line (CLV) test vs Kalshi, 2026", lines)
    print("\n".join(lines))


if __name__ == "__main__":
    run(unlock="--unlock-holdout" in sys.argv)
