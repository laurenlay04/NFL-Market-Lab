"""Write out-of-sample model probabilities for the current season into `predictions`.

Trains on every completed season BEFORE the target season, so completed games in the
target season are honest out-of-sample predictions (no peeking).
Usage: python -m nfl_market.predict [season]   (default: latest season in the database)
"""
import sys
from datetime import datetime, timezone

from sklearn.linear_model import LogisticRegression

from nfl_market.db import connect
from nfl_market.model import add_features, load_games

from nfl_market.model import FEATS


def explain(r):
    """Plain-English summary of the two inputs the model actually uses."""
    from nfl_market.model import HOME_ADV
    net = r.elo_diff + HOME_ADV                      # Elo edge for the home team incl. home field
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


def main(season=None):
    df = add_features(load_games())
    season = season or int(df.season.max())
    train = df[(df.season < season) & df.home_win.notna() & (df.h_games >= 3) & (df.a_games >= 3)]
    lr = LogisticRegression().fit(train[FEATS], train.home_win)
    cur = df[df.season == season].copy()
    cur["model_prob"] = lr.predict_proba(cur[FEATS])[:, 1]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = connect()
    conn.executemany(
        "INSERT OR REPLACE INTO predictions (game_id, model_home_prob, elo_home_prob, updated_at, reason) VALUES (?,?,?,?,?)",
        [(r.game_id, float(r.model_prob), float(r.elo_prob), now, explain(r)) for r in cur.itertuples()])
    conn.commit()
    print(f"Wrote {len(cur)} predictions for {season} (trained on {len(train)} games)")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
