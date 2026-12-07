"""Do our features add information BEYOND the Vegas line?  (the right test for 'can we beat the market')

Walk-forward, 2020 onward: for each season, fit on earlier seasons only, predict that season.
Model A recalibrates the market alone. Models B-E add features on top of the market's logit.
'gain vs raw' = per-game log-loss improvement over the raw Vegas probability (positive = we beat it),
with a paired bootstrap 95% confidence interval. If the interval includes 0, we have no evidence.

Usage: python -m nfl_market.research.edge_test
"""
import numpy as np
import nflreadpy as nfl
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nfl_market.model import add_features, load_games

SEED, BOOT = 0, 2000
rng = np.random.default_rng(SEED)
lg = lambda p: np.log(p / (1 - p))


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def main():
    df = add_features(load_games())
    years = sorted(df.season.unique())
    s = nfl.load_schedules([int(y) for y in years]).to_pandas()[
        ["game_id", "away_rest", "home_rest", "div_game", "roof", "temp", "wind"]]
    df = df.merge(s, on="game_id", how="left")
    df = df[df.home_win.notna() & df.vegas_prob.notna() & (df.h_games >= 3) & (df.a_games >= 3)].copy()
    df["logit_mkt"] = lg(df.vegas_prob.clip(.02, .98))
    df["rest_diff"] = (df.home_rest - df.away_rest).clip(-7, 7).fillna(0)
    df["div"] = df.div_game.fillna(0)
    dome = df.roof.isin(["dome", "closed"])
    df["wind_hi"] = ((df.wind.fillna(0) >= 15) & ~dome).astype(int)
    df["cold"] = ((df.temp.fillna(60) <= 32) & ~dome).astype(int)

    base = ["logit_mkt"]
    sets = {
        "A market only, recalibrated": base,
        "B + our model (elo, form)": base + ["elo_diff", "form_diff"],
        "C + injuries": base + ["qb_out_diff", "out_diff"],
        "D + rest, division, weather": base + ["rest_diff", "div", "wind_hi", "cold"],
        "E everything": base + ["elo_diff", "form_diff", "qb_out_diff", "out_diff",
                                "rest_diff", "div", "wind_hi", "cold"],
    }
    res = {k: [] for k in sets}; raw, ys = [], []
    for season in range(2020, int(df.season.max()) + 1):
        tr, te = df[df.season < season], df[df.season == season]
        if te.empty:
            continue
        ys.append(te.home_win.values); raw.append(te.vegas_prob.values)
        for k, cols in sets.items():
            m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000)).fit(tr[cols], tr.home_win)
            res[k].append(m.predict_proba(te[cols])[:, 1])
    y, raw = np.concatenate(ys), np.concatenate(raw); n = len(y); base_loss = ll(raw, y)
    print(f"walk-forward, {n} games (log loss: lower is better)")
    print(f"  {'raw Vegas line':<34} logloss {base_loss.mean():.4f}   Brier {np.mean((raw - y) ** 2):.4f}")
    for k in sets:
        p = np.concatenate(res[k]); d = base_loss - ll(p, y)
        boots = [d[rng.integers(0, n, n)].mean() for _ in range(BOOT)]
        lo, hi = np.percentile(boots, [2.5, 97.5])
        print(f"  {k:<34} logloss {ll(p, y).mean():.4f}   gain vs raw {d.mean():+.4f} [95% CI {lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()
