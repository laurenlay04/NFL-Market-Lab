"""Hypothesis lab: does an idea add information BEYOND the Vegas moneyline?

Why this exists: with enough ideas, some will look great by luck. So every idea here is
  1. declared in HYPOTHESES below BEFORE any result is seen (the text is the pre-registration),
  2. tested the same way: walk-forward (train on earlier seasons only), compared with the raw
     market probability, with a paired-bootstrap 95% interval and a two-sided p-value,
  3. corrected for testing many ideas at once (Benjamini-Hochberg false discovery rate),
  4. checked against placebos (random noise features) to prove the machinery gives ~5% false alarms,
  5. never allowed to touch the HOLDOUT season (the current season) unless you pass --unlock-holdout.

Gain = per-game log-loss improvement over the raw market probability. Positive = the idea helped.
A result only counts as a finding if its BH-adjusted q-value < 0.10 AND it later survives the holdout.

Usage:
    python -m nfl_market.research.hypothesis_lab                 # run every hypothesis, write experiments/
    python -m nfl_market.research.hypothesis_lab --only wind_hi cold
    python -m nfl_market.research.hypothesis_lab --unlock-holdout   # one-time final exam on the holdout season (logged!)
"""
import argparse
import math
from datetime import date
from pathlib import Path

import numpy as np
from nfl_market.paths import EXPERIMENTS
import pandas as pd

HOLDOUT_SEASON = 2027          # untouched until --unlock-holdout. 2026 was unlocked once on 2026-12-07 (early-line test, see LOG.md)
HISTORY_FROM = 1999            # for head-to-head history
TRAIN_FROM, EVAL_FROM = 2010, 2016
BOOT, SEED = 2000, 0
WEST = {"LA", "LAC", "SF", "SEA", "LV", "ARI", "DEN", "OAK", "SD", "STL"}

# (column, plain-English hypothesis declared in advance, why we thought it)
HYPOTHESES = [
    ("wind_hi", "Games with wind >= 15 mph (outdoors) favor the underdog.",
     "Wind cuts passing; fewer possessions that matter, so more randomness."),
    ("cold", "Games at <= 32F (outdoors) favor the home team more than the price says.",
     "Home teams are used to the cold; visitors less so."),
    ("dome_visitor_cold", "A dome team visiting a cold outdoor stadium (<= 40F) underperforms the price.",
     "Climate shock; a common media narrative."),
    ("primetime", "Evening games (8pm ET or later) favor the home team more than the price says.",
     "Crowd and routine effects under the lights."),
    ("west_away_early", "West-coast teams playing a 1pm ET game away from the west coast underperform.",
     "Body clock: 10am Pacific kickoff."),
    ("rest_diff", "More rest days than the opponent helps beyond what the price says.",
     "Recovery; the market may under-weight Thursday short weeks."),
    ("short_rest_diff", "A team on short rest (<= 6 days) underperforms vs. a team that is not.",
     "Thursday-night fatigue."),
    ("bye_diff", "A team coming off a bye (>= 10 days) outperforms vs. one that is not.",
     "Extra preparation and healing."),
    ("div_game", "Division games favor the home team less (opponents know each other).",
     "Familiarity compresses home advantage."),
    ("h2h", "Recent head-to-head results at this venue predict the game beyond the price.",
     "The 'Browns beat the Steelers at home 10 times' idea."),
    ("revenge_diff", "A team that lost the last meeting by 10+ outperforms the price.",
     "Revenge narrative."),
    ("last_margin_diff", "The market over-reacts to each team's last game margin.",
     "Recency bias: 'the Steelers beat the Broncos 27-5'."),
    ("qb_change_diff", "A team that changed starting QB since its last game is mispriced.",
     "Rally effect or chaos, depending on the story you believe."),
    ("streak_diff", "Win streaks carry momentum beyond the price.",
     "Hot-hand belief."),
]


# BATCH 2: declared on 2026-12-06, AFTER seeing batch-1 results (all null). Stated here so nobody mistakes
# these for original pre-registrations; they are corrected for jointly with batch 1 (17 tests).
BATCH2 = [
    ("qb_resid_diff", "A QB who has beaten the market's expected margin keeps doing so (his shrunk average residual vs the spread).",
     "The market may under-credit QBs who consistently outperform their team context."),
    ("qb_exp_diff", "The QB with more career starts in the data outperforms what the price says.",
     "Inexperienced QBs may be under-penalized."),
    ("team_resid_diff", "A team that has beaten the market's expected margin keeps doing so; a 'public team' premium is the opposite sign.",
     "Persistent mispricing of popular or unpopular teams."),
]
HYPOTHESES = HYPOTHESES + BATCH2
QB_PRIOR, TEAM_PRIOR = 8, 30          # shrinkage: sum / (n + prior); more games = more weight


def devig(h, a):
    ph = np.where(h < 0, -h / (-h + 100), 100 / (h + 100))
    pa = np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
    return ph / (ph + pa)


def log_loss(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ----------------------------------------------------------------------------- features
def build(sched: pd.DataFrame) -> pd.DataFrame:
    """One row per game with every hypothesis feature, using ONLY information known before kickoff."""
    s = sched[sched.game_type.notna()].sort_values(["gameday", "game_id"]).reset_index(drop=True).copy()
    played = s.home_score.notna() & s.away_score.notna()
    s["home_margin"] = (s.home_score - s.away_score).where(played)

    # per-team game log (long format) -> previous margin, previous QB, win streak
    long = pd.concat([
        pd.DataFrame({"game_id": s.game_id, "team": s.home_team, "season": s.season, "week": s.week,
                      "margin": s.home_margin, "qb": s.home_qb_id, "side": "home"}),
        pd.DataFrame({"game_id": s.game_id, "team": s.away_team, "season": s.season, "week": s.week,
                      "margin": -s.home_margin, "qb": s.away_qb_id, "side": "away"})])
    order = s[["game_id"]].reset_index().rename(columns={"index": "ord"})
    long = long.merge(order, on="game_id").sort_values(["team", "ord"])
    g = long.groupby("team")
    long["prev_season"] = g.season.shift(1)
    long["prev_margin"] = g.margin.shift(1)
    long["prev_qb"] = g.qb.shift(1)
    same = long.prev_season == long.season
    long["last_margin"] = long.prev_margin.where(same, 0).fillna(0).clip(-21, 21) / 21.0
    long["qb_change"] = ((long.qb != long.prev_qb) & same & long.qb.notna() & long.prev_qb.notna()).astype(int)
    streak, cur, prev_team, prev_season = [], 0, None, None
    for t, se, m in zip(long.team, long.season, long.margin):   # streak BEFORE this game
        if t != prev_team or se != prev_season:
            cur = 0
        streak.append(cur)
        cur = (cur + 1 if m > 0 else 0) if pd.notna(m) else cur
        prev_team, prev_season = t, se
    long["streak"] = np.minimum(streak, 5)
    for side in ("home", "away"):
        part = long[long.side == side].set_index("game_id")
        for c in ("last_margin", "qb_change", "streak"):
            s[f"{side}_{c}"] = s.game_id.map(part[c])
    s["last_margin_diff"] = s.home_last_margin - s.away_last_margin
    s["qb_change_diff"] = s.home_qb_change - s.away_qb_change
    s["streak_diff"] = s.home_streak - s.away_streak

    # head-to-head at this venue (last 10), and revenge (last meeting any venue within 2 years)
    hist, last_meet = {}, {}
    h2h, revenge = [], []
    for r in s.itertuples():
        past = hist.get((r.home_team, r.away_team), [])[-10:]
        h2h.append((sum(past) - len(past) / 2) / math.sqrt(len(past)) if len(past) >= 3 else 0.0)
        key, rv = frozenset((r.home_team, r.away_team)), 0
        lm = last_meet.get(key)
        if lm is not None and (pd.Timestamp(r.gameday) - lm[0]).days <= 730:
            m_home = lm[2] if lm[1] == r.home_team else -lm[2]    # last meeting margin for today's home team
            rv = int(m_home <= -10) - int(m_home >= 10)
        revenge.append(rv)
        if pd.notna(r.home_margin) and r.home_margin != 0:
            hist.setdefault((r.home_team, r.away_team), []).append(int(r.home_margin > 0))
            last_meet[key] = (pd.Timestamp(r.gameday), r.home_team, r.home_margin)
    s["h2h"], s["revenge_diff"] = h2h, revenge

    # batch 2: spread-residual track records, using ONLY games before this one
    qb_sum, qb_n, tm_sum, tm_n = {}, {}, {}, {}
    f_qr, f_qe, f_tr = [], [], []
    for r in s.itertuples():
        hq, aq = r.home_qb_id, r.away_qb_id
        sh = lambda tot, n, k, prior: tot.get(k, 0.0) / (n.get(k, 0) + prior) if pd.notna(k) else 0.0
        f_qr.append(sh(qb_sum, qb_n, hq, QB_PRIOR) - sh(qb_sum, qb_n, aq, QB_PRIOR))
        f_qe.append((math.log1p(qb_n.get(hq, 0)) if pd.notna(hq) else 0.0) - (math.log1p(qb_n.get(aq, 0)) if pd.notna(aq) else 0.0))
        f_tr.append(sh(tm_sum, tm_n, r.home_team, TEAM_PRIOR) - sh(tm_sum, tm_n, r.away_team, TEAM_PRIOR))
        if pd.notna(r.home_margin) and pd.notna(r.spread_line):                      # update AFTER recording features
            res = float(r.home_margin - r.spread_line)
            for key, val in ((hq, res), (aq, -res)):
                if pd.notna(key):
                    qb_sum[key] = qb_sum.get(key, 0.0) + val; qb_n[key] = qb_n.get(key, 0) + 1
            for key, val in ((r.home_team, res), (r.away_team, -res)):
                tm_sum[key] = tm_sum.get(key, 0.0) + val; tm_n[key] = tm_n.get(key, 0) + 1
    s["qb_resid_diff"], s["qb_exp_diff"], s["team_resid_diff"] = f_qr, f_qe, f_tr

    # situational
    outdoor = ~s.roof.isin(["dome", "closed"])
    s["wind_hi"] = ((s.wind.fillna(0) >= 15) & outdoor).astype(int)
    s["cold"] = ((s.temp.fillna(60) <= 32) & outdoor).astype(int)
    home_games = s[s.roof.notna()].assign(is_dome=lambda d: d.roof.isin(["dome", "closed"]).astype(int))
    dome_share = home_games.groupby(["season", "home_team"]).is_dome.mean()
    away_dome = pd.Series([dome_share.get((se, t), 0) >= .5 for se, t in zip(s.season, s.away_team)], index=s.index)
    s["dome_visitor_cold"] = (away_dome & outdoor & (s.temp.fillna(60) <= 40)).astype(int)
    hour = pd.to_numeric(s.gametime.str.slice(0, 2), errors="coerce") + pd.to_numeric(s.gametime.str.slice(3, 5), errors="coerce") / 60
    s["primetime"] = (hour >= 20).astype(int)
    s["west_away_early"] = (s.away_team.isin(WEST) & ~s.home_team.isin(WEST) & (hour <= 13.5)).astype(int)
    s["rest_diff"] = (s.home_rest - s.away_rest).clip(-7, 7).fillna(0)
    s["short_rest_diff"] = (s.home_rest <= 6).astype(int) - (s.away_rest <= 6).astype(int)
    s["bye_diff"] = (s.home_rest >= 10).astype(int) - (s.away_rest >= 10).astype(int)
    s["div_game"] = s.div_game.fillna(0)

    s["mkt"] = devig(s.home_moneyline.values.astype(float), s.away_moneyline.values.astype(float))
    s["y"] = (s.home_margin > 0).astype(float)
    s["valid"] = played & s.mkt.notna() & (s.home_margin != 0)
    return s


# ----------------------------------------------------------------------------- statistics
def walk_forward(d: pd.DataFrame, cols, train_from=TRAIN_FROM, eval_from=EVAL_FROM, eval_to=None):
    """Return (market_prob, model_prob, y, coef) over all evaluation seasons."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    mk, pm, ys = [], [], []
    eval_to = eval_to or d.season.max()
    for season in range(eval_from, eval_to + 1):
        tr = d[(d.season < season) & (d.season >= train_from)]; te = d[d.season == season]
        if te.empty or len(tr) < 200:
            continue
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(tr[cols], tr.y)
        pm.append(m.predict_proba(te[cols])[:, 1]); mk.append(te.mkt.values); ys.append(te.y.values)
    return np.concatenate(mk), np.concatenate(pm), np.concatenate(ys)


def paired_boot(diff, rng, B=BOOT):
    n = len(diff)
    idx = rng.integers(0, n, size=(B, n))
    boots = diff[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = 2 * min((boots <= 0).mean(), (boots >= 0).mean())
    return diff.mean(), lo, hi, max(p, 1.0 / B)


def benjamini_hochberg(pvals):
    p = np.asarray(pvals); n = len(p); order = np.argsort(p)
    q = np.empty(n); prev = 1.0
    for rank, i in zip(range(n, 0, -1), order[::-1]):
        prev = min(prev, p[i] * n / rank); q[i] = prev
    return q


def effect_in_points(d, col):
    """Plain-English size: change in home win chance (points, at a 50% game) per +1 SD of the feature."""
    from sklearn.linear_model import LogisticRegression
    X = d[["logit_mkt", col]].copy(); sd = X[col].std() or 1.0
    X[col] = (X[col] - X[col].mean()) / sd
    m = LogisticRegression(C=0.5, max_iter=2000).fit(X, d.y)
    return float(m.coef_[0][1]) * 25.0     # log-odds * 0.25 ~ probability at 50%, x100 for points


def lr_test(d, col):
    """In-sample likelihood-ratio test: does `col` help explain outcomes beyond the market line at all?
    More sensitive than the walk-forward test (it answers 'is there an effect', not 'could we have used it')."""
    from scipy.stats import chi2
    from sklearn.linear_model import LogisticRegression
    y = d.y.values
    m0 = LogisticRegression(C=1e12, max_iter=2000).fit(d[["logit_mkt"]], y)
    m1 = LogisticRegression(C=1e12, max_iter=2000).fit(d[["logit_mkt", col]], y)
    ll0 = -log_loss(m0.predict_proba(d[["logit_mkt"]])[:, 1], y).sum()
    ll1 = -log_loss(m1.predict_proba(d[["logit_mkt", col]])[:, 1], y).sum()
    return float(m1.coef_[0][1]), float(chi2.sf(max(2 * (ll1 - ll0), 0.0), 1))


def power_check(use, rng_seed=7, sims=40, effects=(2, 5, 10)):
    """Plant a REAL effect of known size on 20% of games and count how often each test finds it
    (p<0.05, correct sign). Tells us what size of edge this lab could ever see."""
    out = {}
    base = use[use.season >= TRAIN_FROM].copy()
    for pts in effects:
        beta = pts / 25.0                      # log-odds that moves a 50% game by `pts` points
        lr_hits = wf_hits = 0
        for k in range(sims):
            r = np.random.default_rng(rng_seed * 1000 + k)
            d = base.copy()
            d["z"] = (r.random(len(d)) < 0.20).astype(float)
            d["y"] = (r.random(len(d)) < 1 / (1 + np.exp(-(d.logit_mkt + beta * d.z)))).astype(float)
            coef, p_lr = lr_test(d, "z")
            lr_hits += int(p_lr < 0.05 and coef > 0)
            mk, pm, y = walk_forward(d, ["logit_mkt", "z"])
            gain, lo, hi, p = paired_boot(log_loss(mk, y) - log_loss(pm, y), r, B=500)
            wf_hits += int(p < 0.05 and gain > 0)
        out[pts] = (lr_hits / sims, wf_hits / sims)
    return out


def run(args):
    import nflreadpy as nfl
    rng = np.random.default_rng(SEED)
    sched = nfl.load_schedules(list(range(HISTORY_FROM, HOLDOUT_SEASON + 1))).to_pandas()
    df = build(sched)
    df["logit_mkt"] = np.log(df.mkt.clip(.02, .98) / (1 - df.mkt.clip(.02, .98)))
    reg = df[df.valid & (df.game_type == "REG")].copy()
    holdout_n = int((reg.season == HOLDOUT_SEASON).sum())
    use = reg[reg.season <= (HOLDOUT_SEASON if args.unlock_holdout else HOLDOUT_SEASON - 1)]
    print(f"{len(use[use.season >= EVAL_FROM])} evaluation games {EVAL_FROM}-{use.season.max()}; "
          f"holdout {HOLDOUT_SEASON}: {holdout_n} games {'UNLOCKED' if args.unlock_holdout else 'locked (untouched)'}")
    todo = [h for h in HYPOTHESES if not args.only or h[0] in args.only]

    rows = []
    for col, text, why in todo:
        mk, pm, y = walk_forward(use, ["logit_mkt", col])
        diff = log_loss(mk, y) - log_loss(pm, y)
        gain, lo, hi, p = paired_boot(diff, rng)
        coef, p_lr = lr_test(use[use.season >= TRAIN_FROM], col)
        rows.append({"hypothesis": col, "claim": text, "n_games": len(y), "gain_logloss": gain, "ci_lo": lo, "ci_hi": hi,
                     "p_value": p, "p_lr": p_lr, "coef_lr": coef,
                     "effect_pts_per_sd": effect_in_points(use[use.season >= TRAIN_FROM], col),
                     "share_nonzero": float((use[col] != 0).mean())})
    res = pd.DataFrame(rows)
    res["q_value_bh"] = benjamini_hochberg(res.p_lr.values)           # existence test drives discovery
    res["verdict"] = np.where(res.q_value_bh < 0.10, "candidate (needs holdout)", "no evidence")
    res["usable"] = res.ci_lo > 0                                       # walk-forward interval clears zero
    res = res.sort_values("p_lr").reset_index(drop=True)

    # placebo check: random features should be 'significant' about 5% of the time
    nplace, fa, fa_lr = 100, 0, 0
    base = use.copy()
    for k in range(nplace):
        base["noise"] = np.random.default_rng(1000 + k).standard_normal(len(base))
        mk, pm, y = walk_forward(base, ["logit_mkt", "noise"])
        if paired_boot(log_loss(mk, y) - log_loss(pm, y), rng, B=500)[3] < 0.05:
            fa += 1
        if lr_test(base, "noise")[1] < 0.05:
            fa_lr += 1
    print(f"placebo check: random features reached p<0.05 in {fa_lr} of {nplace} in-sample tests and {fa} of {nplace} walk-forward tests (about 5 expected)")

    pw = power_check(use)
    print("power check (real edge planted in 20% of games; found by in-sample / walk-forward test): " +
          ", ".join(f"{k} pts: {v[0]:.0%} / {v[1]:.0%}" for k, v in pw.items()))
    out = EXPERIMENTS; out.mkdir(exist_ok=True)
    tag = "holdout" if args.unlock_holdout else "walkforward"
    res.to_csv(out / f"results_{tag}.csv", index=False)
    show = res[["hypothesis", "p_lr", "q_value_bh", "gain_logloss", "ci_lo", "ci_hi", "verdict"]]
    with pd.option_context("display.width", 200, "display.float_format", "{:+.4f}".format):
        print(show.to_string(index=False))
    write_log(out / "LOG.md", res, len(use[use.season >= EVAL_FROM]), use.season.max(), fa, fa_lr, nplace, args, pw)
    return res


def write_log(path, res, n, last, fa, fa_lr, nplace, args, pw):
    lines = [f"\n## Run {date.today()} " + ("(HOLDOUT UNLOCKED)" if args.unlock_holdout else "(walk-forward, holdout locked)"),
             f"\n{n} games, seasons {EVAL_FROM}-{last}. Baseline: raw Vegas moneyline probability (vig removed). "
             + (f"{len(res)} hypotheses tested together, all declared in advance.\n" if not any(h in {b[0] for b in BATCH2} for h in res.hypothesis) else
              f"{len(res)} hypotheses tested together: batch 1 ({sum(h not in {b[0] for b in BATCH2} for h in res.hypothesis)}, declared in advance) plus "
              f"batch 2 ({sum(h in {b[0] for b in BATCH2} for h in res.hypothesis)}, declared after batch 1 came back null).\n"),
             f"- Placebo check: random noise features reached p<0.05 in {fa_lr}/{nplace} in-sample tests and {fa}/{nplace} walk-forward tests (about 5 expected).",
             "- Power check (a REAL edge planted in 20% of games; share of runs the in-sample / walk-forward test found it): "
             + ", ".join(f"{k} pts {v[0]:.0%} / {v[1]:.0%}" for k, v in pw.items()) + ".\n",
             "| Hypothesis | Games affected | In-sample p | BH q | Walk-forward gain (log loss) | Verdict |", "|---|---|---|---|---|---|"]
    for r in res.itertuples():
        lines.append(f"| {r.hypothesis} | {r.share_nonzero:.0%} | {r.p_lr:.3f} | {r.q_value_bh:.3f} | "
                     f"{r.gain_logloss:+.4f} [{r.ci_lo:+.4f}, {r.ci_hi:+.4f}] | {r.verdict} |")
    lines.append("\nIn-sample p asks whether the idea explains outcomes beyond the market at all. Walk-forward gain asks whether it "
                 "would have improved real out-of-sample predictions. Gain > 0 means better than the raw market; intervals including 0 are no evidence. "
                 "A non-significant result is weak evidence of absence when the power above is low.\n")
    first = not path.exists()
    with open(path, "a") as f:
        if first:
            f.write("# Experiment log\n\nEvery run is appended here, including the null results.\n")
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="run just these hypothesis columns")
    ap.add_argument("--unlock-holdout", action="store_true", help="include the holdout season (do this once)")
    run(ap.parse_args())
