"""In-game win probability: given the score, clock, field position and the pregame line, how likely is the home team to win?

Trained on nflverse play-by-play. Everything is written from the HOME team's point of view so the live feed (which reports
a home/away score, a clock and a ball position) maps straight in. Evaluated on seasons it never saw, against nflfastR's
published win probabilities as an outside benchmark. The fair comparison is nflfastR's vegas_home_wp, which (like this model)
uses the pregame spread; home_wp ignores the spread and is shown only for reference.

    python -m nfl_market.live.wp_model               # train 2016-2022, test 2023-2025, write the report, save the model for live use
"""
import json
import pickle

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from nfl_market.paths import DATA, EXPERIMENTS
from nfl_market.research.calibration import log

MODEL_PATH = DATA / "wp_model.pkl"
FEATS = ["home_diff", "secs", "half_secs", "qtr", "off_home", "yardline_100", "down", "ydstogo", "home_to", "away_to",
         "spread", "lead_scaled", "spread_time", "goal_to_go"]
MONO = [1] + [0] * (len(FEATS) - 1)                       # a bigger home lead never lowers the home win chance
PLAYS = {"pass", "run", "punt", "field_goal", "kickoff", "qb_kneel", "qb_spike", "extra_point"}
TRAIN_END = 2022


def make_features(home_diff, secs, half_secs, qtr, off_home, yardline_100, down, ydstogo, home_to, away_to, spread):
    """Vectorised feature builder shared by training and the live feed. Inputs can be scalars or arrays."""
    a = lambda x: np.asarray(x, dtype=float)
    hd, s, hs, q, oh, yl, dn, yd, ht, at, sp = np.broadcast_arrays(*map(np.atleast_1d, map(a, (home_diff, secs, half_secs, qtr, off_home, yardline_100, down, ydstogo, home_to, away_to, spread))))
    return np.column_stack([hd, s, hs, q, oh, yl, dn, yd, ht, at, sp, hd / np.sqrt(s / 60 + 1), sp * s / 3600, (yd >= yl).astype(float)])


def load_plays(seasons):
    import nflreadpy as nfl
    p = nfl.load_pbp(list(seasons)).to_pandas()
    p = p[p.season_type.eq("REG") & p.play_type.isin(PLAYS) & p.posteam.notna() & p.qtr.le(4) & p.game_seconds_remaining.notna()].copy()
    p = p[p.result.notna() & (p.result != 0) & p.spread_line.notna()]
    p["down"] = p.down.fillna(0); p["ydstogo"] = p.ydstogo.fillna(10); p["yardline_100"] = p.yardline_100.fillna(75)
    p["home_to"] = np.where(p.posteam == p.home_team, p.posteam_timeouts_remaining, p.defteam_timeouts_remaining)
    p["away_to"] = np.where(p.posteam == p.home_team, p.defteam_timeouts_remaining, p.posteam_timeouts_remaining)
    p["home_to"] = p.home_to.fillna(3); p["away_to"] = p.away_to.fillna(3)
    X = make_features(p.total_home_score - p.total_away_score, p.game_seconds_remaining, p.half_seconds_remaining, p.qtr,
                      (p.posteam == p.home_team), p.yardline_100, p.down, p.ydstogo, p.home_to, p.away_to, p.spread_line)
    out = pd.DataFrame(X, columns=FEATS, index=p.index)
    out["y"] = (p.result > 0).astype(float); out["season"] = p.season; out["game_id"] = p.game_id
    out["nflfastr"] = p.home_wp.values
    out["nflfastr_vegas"] = p.vegas_home_wp.values
    return out.dropna(subset=FEATS)


def fit(df):
    return HistGradientBoostingClassifier(max_depth=6, learning_rate=0.08, max_iter=260, min_samples_leaf=250, l2_regularization=1.0,
                                          monotonic_cst=MONO, random_state=0).fit(df[FEATS].to_numpy(), df.y)


def predict(model, **s):
    """Home win probability for one game state. Keys: home_diff, secs, half_secs, qtr, off_home, yardline_100, down, ydstogo,
    home_to, away_to, spread. Overtime and unknown possession are not supported (returns None)."""
    if s.get("qtr", 1) > 4 or s.get("off_home") is None:
        return None
    return float(model.predict_proba(make_features(**s))[:, 1][0])


def save(model, path=MODEL_PATH):
    path.parent.mkdir(exist_ok=True); pickle.dump(model, open(path, "wb"))


def load(path=MODEL_PATH):
    if not path.exists():
        raise FileNotFoundError("No saved win-probability model. Run: python -m nfl_market.live.wp_model")
    return pickle.load(open(path, "rb"))


def bucket(secs):
    return pd.cut(secs, [-1, 300, 900, 1800, 2700, 3601], labels=["last 5 min", "Q4 before last 5", "Q3", "Q2", "Q1"])


def run(first=2016, last=2025):
    d = load_plays(range(first, last + 1))
    tr, te = d[d.season <= TRAIN_END], d[d.season > TRAIN_END].copy()
    m = fit(tr)
    te["p"] = m.predict_proba(te[FEATS].to_numpy())[:, 1]
    te["pre"] = 1 / (1 + np.exp(-0.145 * te.spread))                       # pregame-only baseline: the line, never updated
    ok = te.nflfastr.notna() & te.nflfastr_vegas.notna(); T = te[ok]
    sc = lambda p, y: float(np.mean((p - y) ** 2))
    rng = np.random.default_rng(0)

    def gap(g, B=1000):
        """Brier(nflfastR with spread) minus Brier(ours), positive = ours better; 95% interval resampling whole games."""
        G = g.assign(a=(g.p - g.y) ** 2, b=(g.nflfastr_vegas - g.y) ** 2).groupby("game_id").agg(a=("a", "sum"), b=("b", "sum"), n=("a", "size"))
        a, b, n = G.a.values, G.b.values, G.n.values
        bs = [(b[i].sum() - a[i].sum()) / n[i].sum() for i in (rng.integers(0, len(G), len(G)) for _ in range(B))]
        return (b.sum() - a.sum()) / n.sum(), *np.percentile(bs, [2.5, 97.5])

    def row(name, g):
        d, lo, hi = gap(g)
        return {"slice": name, "plays": len(g), "ours": sc(g.p, g.y), "nflfastR_vegas": sc(g.nflfastr_vegas, g.y),
                "nflfastR_no_spread": sc(g.nflfastr, g.y), "pregame line only": sc(g.pre, g.y), "gain": d, "gain_lo": lo, "gain_hi": hi}
    rows = [row("all plays", T)] + [row(str(b), g) for b, g in T.groupby(bucket(T.secs), observed=True)]
    R = pd.DataFrame(rows)
    cal = T.assign(bin=pd.cut(T.p, np.linspace(0, 1, 11), include_lowest=True)).groupby("bin", observed=True).agg(n=("y", "size"), said=("p", "mean"), happened=("y", "mean"))
    EXPERIMENTS.mkdir(exist_ok=True); R.to_csv(EXPERIMENTS / "wp_eval.csv", index=False); cal.to_csv(EXPERIMENTS / "wp_calibration.csv")
    lines = [f"Trained on {first}-{TRAIN_END} ({len(tr):,} plays), tested on {TRAIN_END+1}-{last} ({len(T):,} plays, games never seen). Brier, lower is better.", "",
             "Fair benchmark: nflfastR's vegas_home_wp (uses the pregame spread, like this model). Its home_wp ignores the spread and is shown for reference only.", "",
             "| Slice | Plays | This model | nflfastR (with spread) | This model better by [95% CI, by game] | nflfastR (no spread) | Pregame line only |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {r['slice']} | {r['plays']:,} | {r['ours']:.4f} | {r['nflfastR_vegas']:.4f} | {r['gain']:+.4f} [{r['gain_lo']:+.4f}, {r['gain_hi']:+.4f}] | "
              f"{r['nflfastR_no_spread']:.4f} | {r['pregame line only']:.4f} |" for r in rows]
    lines += ["", "Calibration of this model on the test plays (said vs happened): " + "; ".join(f"{c.said:.0%} to {c.happened:.0%}" for c in cal.itertuples())]
    log(EXPERIMENTS / "LOG.md", "In-game win probability model", lines)
    final = fit(d); save(final)                                             # the live model uses every season through `last`
    print("\n".join(lines)); return R, cal


if __name__ == "__main__":
    run()
