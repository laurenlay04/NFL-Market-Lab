"""Write out-of-sample model probabilities for the current season into `predictions`.

Uses model v2 (nfl_market/research/model_v2.py): Elo, recent form, ridge ratings, team EPA, the starting QB's own track
record, rested-starter and home-field terms. Trains on every completed season BEFORE the target season, so completed games
in the target season are honest out-of-sample predictions (no peeking).

Who starts at QB: for games already played, the actual starter. For upcoming games, nflverse's projected starter (or the
team's last starter if none is given); if this week's injury report lists the usual starter out/doubtful and the projection
is still him, an unknown backup (rated at backup level).

If v2 cannot run (for example an nflverse download fails), the older model is used instead so the hourly ledger still gets
pre-kickoff forecasts; its reason text starts with "[Fallback: older model]".

The `predictions` table keeps the same columns (model_home_prob, elo_home_prob, updated_at, reason), so the API and the
website read it exactly as before.

Usage: python -m nfl_market.predict [season]   (default: latest season in the database)
"""
import sys
from datetime import datetime, timezone

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nfl_market.db import connect

BACKUP_QB = "__backup__"       # no stats under this id, so it gets the backup-level prior


def explain(r):
    """Plain-English summary of the old (v1) model's inputs. Kept for reference and tests."""
    from nfl_market.model import HOME_ADV
    net = r.elo_diff + HOME_ADV
    better = r.home_team if r.elo_diff > 0 else r.away_team
    lean = r.home_team if net > 0 else r.away_team
    form = r.home_team if r.form_diff > 0 else r.away_team
    if not r.inj_known:
        inj = "No injury report is out yet for this week, so injuries are not reflected."
    else:
        bits = []
        if r.home_qb_out: bits.append(f"{r.home_team}'s usual starting QB is listed out/doubtful")
        if r.away_qb_out: bits.append(f"{r.away_team}'s usual starting QB is listed out/doubtful")
        bits.append(f"players out/doubtful: {r.home_team} {int(r.home_out_n)}, {r.away_team} {int(r.away_out_n)}")
        inj = "Injury report: " + "; ".join(bits) + "."
    return (f"Ratings: {better} is rated {abs(r.elo_diff):.0f} Elo points higher, but home field for "
            f"{r.home_team} is worth about {HOME_ADV:.0f}, so after that the edge is {abs(net):.0f} "
            f"points for {lean}. Recent form: over the last 4 games {form} has the better scoring "
            f"margin by {abs(r.form_diff):.1f} pts/game. {inj} "
            "The model does not know about weather or who actually starts.")


def explain_v2(r):
    """Plain-English summary of what drove a v2 prediction. Diff features are home minus away."""
    h, a = r.home_team, r.away_team
    side = lambda x: h if x > 0 else a
    bits = [f"Team ratings (time-weighted scoring margins, home field included) favor {side(r.ridge_margin)} by {abs(r.ridge_margin):.1f} pts",
            f"per-play efficiency (EPA) favors {side(r.net_epa_diff)}",
            f"the starting QBs' track records favor {side(r.qb_val_diff)} by about {abs(r.qb_val_diff):.1f} pts"]
    for team, delta in ((h, r.home_qb_delta), (a, r.away_qb_delta)):
        if delta <= -1:
            bits.append(f"{team} is starting a weaker-rated QB than last game (about {abs(delta):.1f} pts worse)")
        elif delta >= 1:
            bits.append(f"{team} is starting a stronger-rated QB than last game (about {delta:.1f} pts better)")
    if r.final_week_diff:
        bits.append("last week of the season: a team with a strong record may rest starters")
    who = ("the actual starters" if r.qb_known else
           "projected starters (nflverse's projection or last game's starter; a backup if the injury report lists the starter out)")
    return ("; ".join(bits) + f". Home field is worth about {r.home_field:.1f} pts lately. QBs used: {who}. "
            "The model does not know about weather or late lineup news.")


def expected_starters(d, inj):
    """QB ids to use. Played games: the actual starter. Unplayed games: nflverse's projected starter if given, else the
    team's last starter; if the injury report lists the usual starter out and the projection is still him, a backup."""
    d = d.copy()
    played = d.home_score.notna() & d.away_score.notna() if "home_score" in d else d.home_qb_id.notna() & d.away_qb_id.notna()
    d["qb_known"] = played
    last = {}
    for i, r in d.iterrows():
        for s in ("home", "away"):
            team, q = r[f"{s}_team"], r[f"{s}_qb_id"]
            if played[i]:
                if pd.notna(q):
                    last[team] = q
                continue
            if pd.isna(q):
                q = last.get(team, BACKUP_QB)
            if inj.get((r.game_id, s), 0) and q == last.get(team):
                q = BACKUP_QB
            d.at[i, f"{s}_qb_id"] = q
    return d


def main_v2(conn, season):
    from nfl_market.research.hypothesis_lab import TRAIN_FROM
    from nfl_market.research.model_shootout import load, ridge_margins
    from nfl_market.research.model_v2 import V2_FEATS, context_features, load_stats, qb_features, team_epa_features

    inj = {}
    for gid, hq, aq in conn.execute("SELECT game_id, home_qb_out, away_qb_out FROM nfl_games WHERE season=?", (season,)):
        inj[(gid, "home")], inj[(gid, "away")] = hq or 0, aq or 0

    d = load(season)
    d["ridge_margin"] = ridge_margins(d)
    qb, tm = load_stats(season)
    d = expected_starters(d, inj)
    d = d.join(qb_features(d, qb))
    d["net_epa_diff"] = team_epa_features(d, tm)
    d = d.join(context_features(d))

    reg = d[d.valid & (d.game_type == "REG")]
    train = reg[(reg.season < season) & (reg.season >= TRAIN_FROM)]
    m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(train[V2_FEATS], train.y)
    cur = d[d.season == season].copy()
    cur["model_prob"] = m.predict_proba(cur[V2_FEATS])[:, 1]
    cur["elo_prob"] = 1 / (1 + 10 ** (-(cur.elo_diff + 48) / 400))
    keep = {g for (g,) in conn.execute("SELECT game_id FROM nfl_games WHERE season=?", (season,))}
    cur = cur[cur.game_id.isin(keep)]
    rows = [(r.game_id, float(r.model_prob), float(r.elo_prob), explain_v2(r)) for r in cur.itertuples()]
    return rows, f"v2, trained on {len(train)} games, {TRAIN_FROM}-{season - 1}"


def main_v1(conn, season):
    """The original model (Elo + form + injury counts, all from the local database). Used only if v2 cannot run."""
    from nfl_market.model import FEATS, add_features, load_games
    df = add_features(load_games())
    train = df[(df.season < season) & df.home_win.notna() & (df.h_games >= 3) & (df.a_games >= 3)]
    lr = LogisticRegression().fit(train[FEATS], train.home_win)
    cur = df[df.season == season].copy()
    cur["model_prob"] = lr.predict_proba(cur[FEATS])[:, 1]
    rows = [(r.game_id, float(r.model_prob), float(r.elo_prob), "[Fallback: older model] " + explain(r)) for r in cur.itertuples()]
    return rows, f"v1 FALLBACK, trained on {len(train)} games"


def main(season=None):
    conn = connect()
    if season is None:
        season = conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    try:
        rows, how = main_v2(conn, season)
    except Exception as e:                      # nflverse download failed, etc.: never block the pre-kickoff ledger
        print(f"WARNING: model v2 failed ({type(e).__name__}: {e}); falling back to the older model", file=sys.stderr)
        rows, how = main_v1(conn, season)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn.executemany(
        "INSERT OR REPLACE INTO predictions (game_id, model_home_prob, elo_home_prob, updated_at, reason) VALUES (?,?,?,?,?)",
        [(g, p, e, now, why) for g, p, e, why in rows])
    conn.commit()
    print(f"Wrote {len(rows)} predictions for {season} ({how})")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
