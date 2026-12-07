"""Model shootout: do stronger models beat the current one, and does ANY of them beat the Vegas line?

Every model is scored the same way: walk-forward (each season predicted only from earlier seasons), same games, same metrics,
paired bootstrap intervals. The holdout season (HOLDOUT_SEASON) stays locked. Candidates:

  elo          Elo rating alone (K=20, home edge 48, 1/3 regression), the baseline.
  current      the live model: logistic regression on Elo gap + recent form (no injury data here, so it is a slight handicap).
  ridge        regularized team ratings fit to margins with time decay (a Massey / Bayesian-style rating), refit every week.
  gbm          gradient-boosted trees on rating, form, rest, travel, weather and track-record features. No market input.
  gbm+market   the same trees given the market line as an input. The real test: can ML add anything to the price?
  blend        market plus the best market-free model, with a weight learned only from earlier seasons.

    python -m nfl_market.research.model_shootout            # about 2 minutes, writes experiments/shootout_*.csv and appends to LOG.md
"""
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nfl_market.model import add_features
from nfl_market.paths import EXPERIMENTS
from nfl_market.research.calibration import log
from nfl_market.research.hypothesis_lab import (EVAL_FROM, HOLDOUT_SEASON, TRAIN_FROM, build, log_loss, paired_boot)

MARGIN_SD = 13.4            # standard deviation of an NFL margin around its expectation
HALF_LIFE_DAYS = 140        # ridge ratings: how fast old games fade. Both settings tuned on 2010-2015 only, never on the evaluation years.
RIDGE_ALPHA = 3.0
lg = lambda p: np.log(np.clip(p, .02, .98) / (1 - np.clip(p, .02, .98)))
sig = lambda x: 1 / (1 + np.exp(-x))

GBM_FEATS = ["elo_diff", "form_diff", "rest_diff", "short_rest_diff", "bye_diff", "div_game", "wind_hi", "cold", "primetime",
             "qb_resid_diff", "team_resid_diff", "qb_exp_diff", "ridge_margin", "week", "dome"]


def load(last=HOLDOUT_SEASON):
    import nflreadpy as nfl
    sched = nfl.load_schedules(list(range(1999, last + 1))).to_pandas()
    d = build(sched)
    d = d[d.game_type.notna()].sort_values(["gameday", "game_id"]).reset_index(drop=True)
    d["home_win"] = d.y
    ef = add_features(d.assign(home_qb_out=0, away_qb_out=0, home_out_n=0, away_out_n=0))
    for c in ("elo_diff", "form_diff"):
        d[c] = ef[c].values
    d["dome"] = d.roof.isin(["dome", "closed"]).astype(int)
    d["logit_mkt"] = lg(d.mkt.fillna(.5))
    return d


def ridge_margins(d, alpha=RIDGE_ALPHA):
    """Pre-game predicted home margin from ratings fit ONLY on earlier games, refit once per (season, week)."""
    teams = sorted(set(d.home_team) | set(d.away_team)); ix = {t: i for i, t in enumerate(teams)}
    nT = len(teams); hi = d.home_team.map(ix).values; ai = d.away_team.map(ix).values
    day = pd.to_datetime(d.gameday).values.astype("datetime64[D]").astype(int)
    played = d.home_margin.notna().values; margin = d.home_margin.fillna(0).values
    X = np.zeros((len(d), nT + 1)); X[np.arange(len(d)), hi] = 1; X[np.arange(len(d)), ai] = -1; X[:, nT] = 1   # last column = home edge
    out = np.zeros(len(d))
    for (_, _), blk in d[d.season >= 2005].groupby(["season", "week"], sort=True):
        i0 = blk.index.min()
        past = np.where(played & (np.arange(len(d)) < i0) & (day < day[blk.index].min()))[0]
        past = past[-9000:]
        if len(past) < 400:
            continue
        w = 0.5 ** ((day[blk.index].min() - day[past]) / HALF_LIFE_DAYS)
        m = Ridge(alpha=alpha, fit_intercept=False).fit(X[past], margin[past], sample_weight=w)
        out[blk.index] = X[blk.index] @ m.coef_
    return out


def fit_predict(kind, tr, te):
    if kind == "elo":
        return sig((te.elo_diff.values + 48) * np.log(10) / 400)
    if kind == "current":
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(tr[["elo_diff", "form_diff"]], tr.y)
        return m.predict_proba(te[["elo_diff", "form_diff"]])[:, 1]
    if kind == "ridge":
        return norm.cdf(te.ridge_margin.values / MARGIN_SD)
    cols = GBM_FEATS + (["logit_mkt"] if kind == "gbm+market" else [])
    m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=180, min_samples_leaf=60,
                                       l2_regularization=2.0, random_state=0).fit(tr[cols], tr.y)
    return m.predict_proba(te[cols])[:, 1]


def run(unlock=False):
    d = load(HOLDOUT_SEASON)
    d["ridge_margin"] = ridge_margins(d)
    reg = d[d.valid & (d.game_type == "REG")].copy()
    last = HOLDOUT_SEASON if unlock else HOLDOUT_SEASON - 1
    reg = reg[reg.season <= last]
    kinds = ["elo", "current", "ridge", "gbm", "gbm+market"]
    rows = []
    for season in range(EVAL_FROM, last + 1):
        tr = reg[(reg.season < season) & (reg.season >= TRAIN_FROM)]; te = reg[reg.season == season]
        part = te[["game_id", "season", "gameday", "home_team", "away_team", "mkt", "y", "home_moneyline", "away_moneyline"]].copy()
        for k in kinds:
            part[f"p_{k}"] = fit_predict(k, tr, te)
        rows.append(part)
    P = pd.concat(rows, ignore_index=True)

    # blend: market + (best market-free model's disagreement), weight learned from earlier seasons only
    P["p_blend"] = np.nan
    free = min(["current", "ridge", "gbm"], key=lambda k: np.mean((P[f"p_{k}"] - P.y) ** 2))
    for season in range(EVAL_FROM + 3, last + 1):
        tr = P[P.season < season]; te = P.season == season
        Z = lambda x: np.column_stack([lg(x.mkt), lg(x[f"p_{free}"]) - lg(x.mkt)])
        m = LogisticRegression(C=1e12, max_iter=500).fit(Z(tr), tr.y)
        P.loc[te, "p_blend"] = m.predict_proba(Z(P[te]))[:, 1]
    P.to_csv(EXPERIMENTS / "shootout_predictions.csv", index=False)

    common = P[P.p_blend.notna()]                                  # identical games for every row of the table
    y = common.y.values; rng = np.random.default_rng(0)
    table = []
    for name in ["market"] + [f"p_{k}" for k in kinds] + ["p_blend"]:
        p = common.mkt.values if name == "market" else common[name].values
        row = {"model": name.replace("p_", ""), "n": len(y), "brier": float(np.mean((p - y) ** 2)), "log_loss": float(log_loss(p, y).mean()),
               "accuracy": float(np.mean((p > .5) == (y > .5)))}
        if name != "market":
            g, lo, hi, pv = paired_boot(log_loss(common.mkt.values, y) - log_loss(p, y), rng)   # > 0: beats the market
            row.update(vs_market_gain=g, ci_lo=lo, ci_hi=hi, p=pv)
        table.append(row)
    T = pd.DataFrame(table)
    T.to_csv(EXPERIMENTS / "shootout_results.csv", index=False)

    cur = common.p_current.values
    gaps = {}
    for k in ["ridge", "gbm"]:
        g, lo, hi, pv = paired_boot(log_loss(cur, y) - log_loss(common[f"p_{k}"].values, y), rng)
        gaps[k] = (g, lo, hi)
    seasons = common.groupby("season").apply(lambda s: pd.Series({"games": len(s), "market": np.mean((s.mkt - s.y) ** 2),
                                                                    "best_free": np.mean((s[f"p_{free}"] - s.y) ** 2)}), include_groups=False)
    lines = [f"{len(y)} regular-season games {common.season.min()}-{common.season.max()}, walk-forward, {HOLDOUT_SEASON} holdout locked. "
             "Brier: lower is better; gain vs market is in log loss, positive = beats the market, with a 95% paired-bootstrap interval.", "",
             "| Model | Brier | Log loss | Accuracy | Gain vs market [95% CI] |", "|---|---|---|---|---|"]
    for r in T.itertuples():
        g = "(the benchmark)" if r.model == "market" else f"{r.vs_market_gain:+.4f} [{r.ci_lo:+.4f}, {r.ci_hi:+.4f}]"
        lines.append(f"| {r.model} | {r.brier:.4f} | {r.log_loss:.4f} | {r.accuracy:.1%} | {g} |")
    lines += ["", "Against the current model: " + "; ".join(f"{k} {v[0]:+.4f} [{v[1]:+.4f}, {v[2]:+.4f}]" for k, v in gaps.items()) +
              " (log-loss gain, positive = better than current).", f"Best market-free model used in the blend: {free}."]
    log(EXPERIMENTS / "LOG.md", "Model shootout", lines)
    with pd.option_context("display.width", 200, "display.float_format", "{:.4f}".format):
        print(T.to_string(index=False)); print(gaps)
    return T


if __name__ == "__main__":
    import sys
    run(unlock="--unlock-holdout" in sys.argv)
