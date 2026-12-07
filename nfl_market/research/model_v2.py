"""Model v2: does a QB- and EPA-aware model close the gap to the Vegas line?

Built after the 2026-12-07 diagnosis: whenever the old model disagreed with the market, the market was right, and the
biggest misses were games the old model could not see coming:
  * a different QB starting (injury, benching, starters resting in the last week),
  * a roster change between seasons (the old Elo just regresses 1/3 toward average),
  * a fixed home-field edge (48 Elo, about 56%) when home teams have won about 53% since 2020.

New inputs, every one computed ONLY from games played before the one being predicted:
  qb_val_diff        starting QB's shrunk EPA per play (passes, sacks, runs), times 35 plays, home minus away.
                     QBs with few plays are pulled toward a backup-level prior, so an unknown starter rates low.
  qb_delta_diff      starting QB's rating minus the rating of whoever started the team's previous game, home minus away.
                     This is the "the usual starter is not playing" signal: injuries, benchings, rested starters.
  net_epa_diff       team offense EPA/play minus defense EPA/play allowed, exponentially weighted, regressed 1/3 each offseason.
  final_week_diff    last regular-season week x team win % so far (strong teams that may rest starters), home minus away.
  home_field         average home margin over the previous 3 seasons (0 at neutral sites).
  plus the old elo_diff, form_diff and the ridge rating margin from the shootout.

Every setting below was chosen before looking at any evaluation-season result and is not tuned.
The starting QB comes from the schedule (who actually started). The closing line knows that too, so this is a fair
fight with the close; it is NOT available days earlier, so do not read this as an early-week edge.

The holdout season (HOLDOUT_SEASON in hypothesis_lab) is never loaded unless --unlock-holdout is passed.
Past seasons of nflverse stats are cached on disk (data/cache/), so only the current season is downloaded each run.

    python -m nfl_market.research.model_v2      # a few minutes (downloads nflverse stats), appends to experiments/LOG.md
"""
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nfl_market.paths import EXPERIMENTS
from nfl_market.research.calibration import log
from nfl_market.research.hypothesis_lab import EVAL_FROM, HOLDOUT_SEASON, TRAIN_FROM, log_loss, paired_boot
from nfl_market.research.model_shootout import MARGIN_SD, lg, load, ridge_margins

# fixed in advance (not tuned)
QB_PRIOR_PLAYS = 150        # a QB needs ~150 plays before his own numbers outweigh the prior
QB_PRIOR_EPA = -0.05        # prior = roughly backup level (league average QB play is about +0.05)
QB_SEASON_DECAY = 0.6       # last season's plays count 60%, two seasons ago 36%, ...
QB_PLAYS_PER_GAME = 35
TEAM_HALF_LIFE_GAMES = 8
TEAM_REGRESS = 1 / 3
STATS_FROM = 2006

V2_FEATS = ["elo_diff", "form_diff", "ridge_margin", "net_epa_diff", "qb_val_diff", "qb_delta_diff",
            "final_week_diff", "home_field"]
GBM_EXTRA = ["rest_diff", "div_game", "wind_hi", "cold", "primetime", "dome", "week"]


# ----------------------------------------------------------------------------- feature builders (pure, testable)
def qb_features(games: pd.DataFrame, qb_games: pd.DataFrame) -> pd.DataFrame:
    """games: one row per game in date order with season, home/away_team, home/away_qb_id.
    qb_games: one row per (game_id, player_id) with epa and plays.
    Returns qb_val_diff and qb_delta_diff (home minus away), plus each side's own delta (home_qb_delta, away_qb_delta,
    in points; negative = a weaker-rated QB than the team's last starter), using only games strictly before each row."""
    stats = {gid: grp for gid, grp in qb_games.groupby("game_id")}
    tot_epa, tot_plays, last_season = {}, {}, {}
    prev_starter = {}
    out_val, out_delta, side_delta = [], [], []

    def rating(q, season):
        if q is None or (isinstance(q, float) and np.isnan(q)):
            return QB_PRIOR_EPA
        if q in last_season and last_season[q] != season:            # decay once per season boundary
            k = QB_SEASON_DECAY ** (season - last_season[q])
            tot_epa[q] *= k; tot_plays[q] *= k; last_season[q] = season
        e, n = tot_epa.get(q, 0.0), tot_plays.get(q, 0.0)
        return (e + QB_PRIOR_EPA * QB_PRIOR_PLAYS) / (n + QB_PRIOR_PLAYS)

    for r in games.itertuples():
        vals, deltas = {}, {}
        for side in ("home", "away"):
            team, q = getattr(r, f"{side}_team"), getattr(r, f"{side}_qb_id")
            q = None if pd.isna(q) else q
            v = rating(q, r.season)
            p = prev_starter.get(team)
            deltas[side] = 0.0 if (p is None or q is None or p == q) else v - rating(p, r.season)
            vals[side] = v
        out_val.append((vals["home"] - vals["away"]) * QB_PLAYS_PER_GAME)
        out_delta.append((deltas["home"] - deltas["away"]) * QB_PLAYS_PER_GAME)
        side_delta.append((deltas["home"] * QB_PLAYS_PER_GAME, deltas["away"] * QB_PLAYS_PER_GAME))
        # update AFTER recording this game's features
        if r.game_id in stats:
            for g in stats[r.game_id].itertuples():
                q = g.player_id
                rating(q, r.season)                                   # applies any pending decay
                tot_epa[q] = tot_epa.get(q, 0.0) + g.epa
                tot_plays[q] = tot_plays.get(q, 0.0) + g.plays
                last_season[q] = r.season
        if r.game_id in stats:                                        # only games actually played set "last starter"
            for side in ("home", "away"):
                q = getattr(r, f"{side}_qb_id")
                if pd.notna(q):
                    prev_starter[getattr(r, f"{side}_team")] = q
    hd, ad = zip(*side_delta) if side_delta else ((), ())
    return pd.DataFrame({"qb_val_diff": out_val, "qb_delta_diff": out_delta,
                         "home_qb_delta": list(hd), "away_qb_delta": list(ad)}, index=games.index)


def team_epa_features(games: pd.DataFrame, team_games: pd.DataFrame) -> pd.Series:
    """Exponentially weighted offense minus defense EPA/play, home minus away, from earlier games only."""
    alpha = 1 - 0.5 ** (1 / TEAM_HALF_LIFE_GAMES)
    off, dfn, seen = {}, {}, {}
    tg = {gid: grp.set_index("team") for gid, grp in team_games.groupby("game_id")}
    out = []
    for r in games.itertuples():
        for t in (r.home_team, r.away_team):
            if t in seen and seen[t] != r.season:
                off[t] = off.get(t, 0.0) * (1 - TEAM_REGRESS); dfn[t] = dfn.get(t, 0.0) * (1 - TEAM_REGRESS)
            seen[t] = r.season
        net = lambda t: off.get(t, 0.0) - dfn.get(t, 0.0)
        out.append(net(r.home_team) - net(r.away_team))
        g = tg.get(r.game_id)
        if g is not None and len(g) == 2:
            for t, o in ((r.home_team, r.away_team), (r.away_team, r.home_team)):
                if t in g.index and o in g.index:
                    o_epa = g.at[t, "epa"] / max(g.at[t, "plays"], 1)
                    d_epa = g.at[o, "epa"] / max(g.at[o, "plays"], 1)
                    off[t] = off.get(t, 0.0) + alpha * (o_epa - off.get(t, 0.0))
                    dfn[t] = dfn.get(t, 0.0) + alpha * (d_epa - dfn.get(t, 0.0))
    return pd.Series(out, index=games.index, name="net_epa_diff")


def context_features(d: pd.DataFrame) -> pd.DataFrame:
    """final_week_diff and home_field, from earlier games only."""
    d = d.copy()
    reg = d.game_type == "REG"
    last_week = d[reg].groupby("season").week.transform("max")
    d["is_final_week"] = 0
    d.loc[reg, "is_final_week"] = (d.loc[reg, "week"] == last_week).astype(int)
    # win % so far this season, before the game
    long = pd.concat([pd.DataFrame({"i": d.index, "team": d.home_team, "season": d.season, "w": (d.home_margin > 0).astype(float).where(d.home_margin.notna())}),
                      pd.DataFrame({"i": d.index, "team": d.away_team, "season": d.season, "w": (d.home_margin < 0).astype(float).where(d.home_margin.notna())})])
    long = long.sort_values("i", kind="stable")
    long["wp"] = long.groupby(["team", "season"]).w.transform(lambda s: s.shift(1).expanding().mean()).fillna(.5)
    wp = long.pivot_table(index="i", columns=long.groupby("i").cumcount(), values="wp")
    d["home_wp"], d["away_wp"] = wp[0].values, wp[1].values
    d["final_week_diff"] = d.is_final_week * ((d.home_wp >= .7).astype(int) - (d.away_wp >= .7).astype(int))
    neutral = d.get("location", pd.Series("Home", index=d.index)).eq("Neutral")
    by_season = d[~neutral & d.home_margin.notna() & reg].groupby("season").home_margin.agg(["sum", "count"])
    hfa = {}
    for s in d.season.unique():
        prev = by_season.loc[[x for x in (s - 1, s - 2, s - 3) if x in by_season.index]]
        hfa[s] = prev["sum"].sum() / prev["count"].sum() if len(prev) else 2.5
    d["home_field"] = np.where(neutral, 0.0, d.season.map(hfa))
    return d[["final_week_diff", "home_field", "is_final_week"]]


# ----------------------------------------------------------------------------- data
def _cached(kind, season, fetch, current):
    """One season of nflverse data. Finished seasons are cached as parquet in data/cache/; the current season is always fresh."""
    from nfl_market.paths import DATA
    path = DATA / "cache" / f"{kind}_{season}.parquet"
    if season < current and path.exists():
        return pd.read_parquet(path)
    df = fetch(season)
    if season < current:
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path, index=False)
    return df


def load_stats(last, current=None):
    """QB-level and team-level per-game EPA and plays for STATS_FROM..last."""
    import nflreadpy as nfl
    from datetime import date
    current = current or date.today().year - (date.today().month < 3)     # NFL season year: Jan-Feb belong to last year's season

    def qb_season(season):
        ps = nfl.load_player_stats([season], summary_level="week").to_pandas()
        ps = ps[ps.position == "QB"].copy()
        f = lambda c: ps[c].fillna(0) if c in ps else 0
        ps["epa"] = f("passing_epa") + f("rushing_epa")
        ps["plays"] = f("attempts") + f("sacks_suffered") + f("carries")
        return ps[ps.plays > 0][["game_id", "player_id", "epa", "plays"]].reset_index(drop=True)

    def team_season(season):
        ts = nfl.load_team_stats([season], summary_level="week").to_pandas()
        g = lambda c: ts[c].fillna(0)
        ts["epa"] = g("passing_epa") + g("rushing_epa")
        ts["plays"] = g("attempts") + g("sacks_suffered") + g("carries")
        return ts[["game_id", "team", "epa", "plays"]].reset_index(drop=True)

    seasons = range(STATS_FROM, last + 1)
    qb = pd.concat([_cached("qb", s, qb_season, current) for s in seasons], ignore_index=True)
    tm = pd.concat([_cached("team", s, team_season, current) for s in seasons], ignore_index=True)
    return qb, tm


def build_v2(last):
    d = load(last)                                    # schedules through `last` only
    d["ridge_margin"] = ridge_margins(d)
    qb, tm = load_stats(last)
    d = d.join(qb_features(d, qb))
    d["net_epa_diff"] = team_epa_features(d, tm)
    d = d.join(context_features(d))
    return d


# ----------------------------------------------------------------------------- evaluation
def fit_predict(kind, tr, te):
    if kind == "v2_logit":
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(tr[V2_FEATS], tr.y)
        return m.predict_proba(te[V2_FEATS])[:, 1]
    if kind == "v2_gbm":
        cols = V2_FEATS + GBM_EXTRA
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=180, min_samples_leaf=60,
                                           l2_regularization=2.0, random_state=0).fit(tr[cols], tr.y)
        return m.predict_proba(te[cols])[:, 1]
    if kind == "current":
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(tr[["elo_diff", "form_diff"]], tr.y)
        return m.predict_proba(te[["elo_diff", "form_diff"]])[:, 1]
    raise ValueError(kind)


def disagreement_test(p, mkt, y, rng):
    """Does (model - market) predict the outcome beyond the market? Coefficient on the disagreement in a
    logistic fit of y on [logit(mkt), logit(p) - logit(mkt)], with a bootstrap interval. >0 means the model knows something."""
    Z = np.column_stack([lg(mkt), lg(p) - lg(mkt)])
    coef = lambda idx: LogisticRegression(C=1e9, max_iter=500).fit(Z[idx], y[idx]).coef_[0][1]
    n = len(y); est = coef(np.arange(n))
    boots = [coef(rng.integers(0, n, n)) for _ in range(300)]
    return est, *np.percentile(boots, [2.5, 97.5])


def run(unlock=False):
    last = HOLDOUT_SEASON if unlock else HOLDOUT_SEASON - 1
    d = build_v2(last)
    reg = d[d.valid & (d.game_type == "REG") & (d.season <= last)].copy()
    kinds = ["current", "v2_logit", "v2_gbm"]
    rows = []
    for season in range(EVAL_FROM, last + 1):
        tr = reg[(reg.season < season) & (reg.season >= TRAIN_FROM)]; te = reg[reg.season == season]
        part = te[["game_id", "season", "week", "home_team", "away_team", "mkt", "y", "home_moneyline", "away_moneyline",
                   "home_qb_name", "away_qb_name"] + V2_FEATS].copy()
        for k in kinds:
            part[f"p_{k}"] = fit_predict(k, tr, te)
        rows.append(part)
    P = pd.concat(rows, ignore_index=True)

    best = min(["v2_logit", "v2_gbm"], key=lambda k: np.mean((P[f"p_{k}"] - P.y) ** 2))
    P["p_v2_blend"] = np.nan
    for season in range(EVAL_FROM + 3, last + 1):
        tr = P[P.season < season]; te = P.season == season
        Z = lambda x: np.column_stack([lg(x.mkt), lg(x[f"p_{best}"]) - lg(x.mkt)])
        m = LogisticRegression(C=1e12, max_iter=500).fit(Z(tr), tr.y)
        P.loc[te, "p_v2_blend"] = m.predict_proba(Z(P[te]))[:, 1]
    P.to_csv(EXPERIMENTS / "model_v2_predictions.csv", index=False)

    rng = np.random.default_rng(0)
    y = P.y.values; mk = P.mkt.values
    table = []
    for name in ["market", "p_current", "p_v2_logit", "p_v2_gbm"]:
        p = mk if name == "market" else P[name].values
        r = {"model": name.replace("p_", ""), "n": len(y), "brier": np.mean((p - y) ** 2), "log_loss": log_loss(p, y).mean(),
             "accuracy": np.mean((p > .5) == (y > .5))}
        if name != "market":
            r["gain"], r["lo"], r["hi"], _ = paired_boot(log_loss(mk, y) - log_loss(p, y), rng)
            r["vs_cur"], r["vs_cur_lo"], r["vs_cur_hi"], _ = paired_boot(log_loss(P.p_current.values, y) - log_loss(p, y), rng)
            r["dis"], r["dis_lo"], r["dis_hi"] = disagreement_test(p, mk, y, rng)
        table.append(r)
    b = P[P.p_v2_blend.notna()]
    bg = paired_boot(log_loss(b.mkt.values, b.y.values) - log_loss(b.p_v2_blend.values, b.y.values), rng)
    T = pd.DataFrame(table)
    T.to_csv(EXPERIMENTS / "model_v2_results.csv", index=False)

    # where the model still disagrees most: who was right?
    P["dis_abs"] = (P[f"p_{best}"] - P.mkt).abs()
    top = P[P.dis_abs >= P.dis_abs.quantile(.9)]
    side_home = top[f"p_{best}"] > top.mkt
    won = np.where(side_home, top.y, 1 - top.y).mean(); priced = np.where(side_home, top.mkt, 1 - top.mkt).mean()

    coefs = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(reg[V2_FEATS], reg.y)[-1].coef_[0]
    lines = [f"{len(y)} regular-season games {P.season.min()}-{P.season.max()}, walk-forward (train from {TRAIN_FROM}), "
             f"{'HOLDOUT UNLOCKED' if unlock else f'{HOLDOUT_SEASON} holdout locked (not even loaded)'}. Gain is per-game log loss, positive = better.", "",
             "| Model | Brier | Log loss | Accuracy | Gain vs market [95% CI] | Gain vs current [95% CI] | Disagreement coef [95% CI] |",
             "|---|---|---|---|---|---|---|"]
    for r in T.itertuples():
        if r.model == "market":
            lines.append(f"| market | {r.brier:.4f} | {r.log_loss:.4f} | {r.accuracy:.1%} | (benchmark) | | |")
        else:
            lines.append(f"| {r.model} | {r.brier:.4f} | {r.log_loss:.4f} | {r.accuracy:.1%} | {r.gain:+.4f} [{r.lo:+.4f}, {r.hi:+.4f}] | "
                         f"{r.vs_cur:+.4f} [{r.vs_cur_lo:+.4f}, {r.vs_cur_hi:+.4f}] | {r.dis:+.3f} [{r.dis_lo:+.3f}, {r.dis_hi:+.3f}] |")
    lines += ["", f"Market + {best} blend (weight learned from earlier seasons only, {len(b)} games {b.season.min()}-{b.season.max()}): "
              f"gain vs market {bg[0]:+.4f} [{bg[1]:+.4f}, {bg[2]:+.4f}].",
              f"Top 10% disagreements ({len(top)} games): the {best} side won {won:.1%}; the market priced that side at {priced:.1%}.",
              "Disagreement coef > 0 with an interval above 0 would mean the model knows something the closing line does not.",
              "Standardized v2_logit weights (all seasons, descriptive only): " + ", ".join(f"{f} {c:+.2f}" for f, c in zip(V2_FEATS, coefs)) + "."]
    log(EXPERIMENTS / "LOG.md", "Model v2: QB + EPA + home field", lines)
    print("\n".join(lines))
    return T


if __name__ == "__main__":
    run(unlock="--unlock-holdout" in sys.argv)
