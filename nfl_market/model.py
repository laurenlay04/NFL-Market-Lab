"""Week 2: baseline + ML win-probability models vs. the betting market.

Features use ONLY information available before kickoff (Elo and rolling
margins are computed from earlier games). Train 2018-2024, validate 2025,
test on completed 2026 games. Benchmarks: Vegas moneyline (all games) and
Kalshi pre-kickoff price (games in market_vs_outcome).

Usage: python model.py
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from nfl_market.db import connect

K, HOME_ADV, REGRESS = 20.0, 48.0, 1 / 3
FEATS = ["elo_diff", "form_diff", "qb_out_diff", "out_diff"]


def load_games():
    conn = connect()
    df = pd.read_sql("SELECT * FROM nfl_games ORDER BY gameday, game_id", conn)
    try:
        mo = pd.read_sql("SELECT game_id, market_home_prob FROM market_vs_outcome", conn)
    except Exception:          # build_dataset.py hasn't been run yet
        mo = pd.DataFrame({"game_id": [], "market_home_prob": []})
    return df.merge(mo, on="game_id", how="left")


def ml_to_prob(ml):
    ml = np.asarray(ml, dtype=float)
    return np.where(ml < 0, -ml / (-ml + 100), 100 / (ml + 100))


def add_features(df):
    """Walk through games in date order; record pre-game ratings, then update."""
    elo, last_season = {}, {}
    margins = {}          # team -> list of recent margins
    rows = []
    for g in df.itertuples():
        h, a = g.home_team, g.away_team
        for t in (h, a):
            if t not in elo:
                elo[t] = 1500.0
            if last_season.get(t) is not None and last_season[t] != g.season:
                elo[t] = 1500 + (elo[t] - 1500) * (1 - REGRESS)   # offseason regression
            last_season[t] = g.season
        eh, ea = elo[h], elo[a]
        rh = np.mean(margins.get(h, [0])[-4:]); ra = np.mean(margins.get(a, [0])[-4:])
        rows.append((eh - ea, rh - ra, len(margins.get(h, [])), len(margins.get(a, []))))
        if pd.notna(g.home_score) and pd.notna(g.away_score):
            margin = g.home_score - g.away_score
            exp_h = 1 / (1 + 10 ** (-(eh + HOME_ADV - ea) / 400))
            res = 1.0 if margin > 0 else 0.5 if margin == 0 else 0.0
            mult = np.log(abs(margin) + 1) * 2.2 / ((abs(eh + HOME_ADV - ea)) * 0.001 + 2.2)
            delta = K * mult * (res - exp_h)
            elo[h] += delta; elo[a] -= delta
            margins.setdefault(h, []).append(margin); margins.setdefault(a, []).append(-margin)
    out = df.copy()
    out[["elo_diff", "form_diff", "h_games", "a_games"]] = rows
    out["elo_prob"] = 1 / (1 + 10 ** (-(out.elo_diff + HOME_ADV) / 400))
    out["vegas_prob"] = ml_to_prob(out.home_moneyline) / (
        ml_to_prob(out.home_moneyline) + ml_to_prob(out.away_moneyline))
    for c in ("home_qb_out", "away_qb_out", "home_out_n", "away_out_n"):
        out[c] = out[c].fillna(0)
    out["qb_out_diff"] = out.home_qb_out - out.away_qb_out      # + means home QB is out
    out["out_diff"] = out.home_out_n - out.away_out_n           # + means home has more players out
    out["home_win"] = np.where(out.home_score.isna(), np.nan,
                               (out.home_score > out.away_score).astype(float))
    return out


def brier(p, y): return float(np.mean((p - y) ** 2))
def acc(p, y): return float(np.mean((p > .5) == (y > .5)))


def report(name, p, y):
    print(f"  {name:<22} Brier {brier(p, y):.4f}   accuracy {acc(p, y):.1%}")


def main():
    df = add_features(load_games())
    df = df[df.home_win.notna() & df.vegas_prob.notna() & (df.h_games >= 3) & (df.a_games >= 3)]
    train, val, test = (df[df.season <= 2024], df[df.season == 2025], df[df.season == 2026])
    feats = FEATS
    print(f"train {len(train)} games | validate {len(val)} | test {len(test)}")

    lr = LogisticRegression().fit(train[feats], train.home_win)
    gb = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150,
                                        l2_regularization=5.0, random_state=0
                                        ).fit(train[feats], train.home_win)

    for label, d in (("VALIDATION 2025", val), ("TEST 2026", test)):
        y = d.home_win.values
        print(f"\n{label} ({len(d)} games)")
        report("Always pick home", np.full(len(d), 0.57), y)
        report("Elo only", d.elo_prob.values, y)
        report("Logistic (+injuries)", lr.predict_proba(d[feats])[:, 1], y)
        report("Gradient boosting", gb.predict_proba(d[feats])[:, 1], y)
        report("Vegas moneyline", d.vegas_prob.values, y)

    k = test[test.market_home_prob.notna()]
    if len(k):
        y = k.home_win.values
        print(f"\nKALSHI GAMES ({len(k)} games, 2026)")
        report("Logistic (+injuries)", lr.predict_proba(k[feats])[:, 1], y)
        report("Gradient boosting", gb.predict_proba(k[feats])[:, 1], y)
        report("Kalshi (pre-kickoff)", k.market_home_prob.values, y)
    print("\nLower Brier = better. If your model can't beat the market, that is a valid, "
          "publishable finding: the market is efficient.")


if __name__ == "__main__":
    main()
