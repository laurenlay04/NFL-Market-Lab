"""Compute team stats, defense-vs-position rankings, player form and a model report card.

Usage: python -m nfl_market.collect.stats_pull [season]      (default: latest season in the database)
Everything is derived from nflverse data via nflreadpy; no betting lines are involved.
"""
import json
import sys

import numpy as np
import pandas as pd
import nflreadpy as nfl

from nfl_market.db import connect

# stat_key -> (position, column) : what an offense's player produces against a defense
STATS = {
    "qb_pass_yds": ("QB", "passing_yards"),
    "rb_rush_yds": ("RB", "rushing_yards"),
    "rb_rec":      ("RB", "receptions"),
    "wr_rec_yds":  ("WR", "receiving_yards"),
    "wr_rec":      ("WR", "receptions"),
    "te_rec_yds":  ("TE", "receiving_yards"),
    "te_rec":      ("TE", "receptions"),
}


def pull_defense_and_players(conn, season):
    p = nfl.load_player_stats([season]).to_pandas()
    p = p[p.season_type == "REG"]
    def_games = p.groupby("opponent_team").week.nunique()
    conn.execute("DELETE FROM def_vs_pos WHERE season=?", (season,))
    conn.execute("DELETE FROM player_form WHERE season=?", (season,))
    for key, (pos, col) in STATS.items():
        sub = p[p.position == pos]
        # --- what each DEFENSE allows to that position, per game
        allowed = sub.groupby("opponent_team")[col].sum() / def_games
        allowed = allowed.dropna()
        ranks = allowed.rank(method="min").astype(int)          # 1 = allows least
        conn.executemany("INSERT INTO def_vs_pos VALUES (?,?,?,?,?,?)",
                         [(season, t, key, float(v), int(def_games[t]), int(ranks[t])) for t, v in allowed.items()])
        # --- each PLAYER's own per-game production (min 4 games played)
        g = sub.groupby(["team", "player_display_name"]).agg(total=(col, "sum"), games=("week", "nunique")).reset_index()
        g = g[g.games >= 4]
        g["per_game"] = g.total / g.games
        conn.executemany("INSERT INTO player_form VALUES (?,?,?,?,?,?)",
                         [(season, r.team, r.player_display_name, key, float(r.per_game), int(r.games)) for r in g.itertuples()])
    save_player_cards(conn, season, p)
    conn.commit()
    print(f"defense-vs-position + player form + player cards saved for {season}")


CARD_POSITIONS = ("QB", "RB", "WR", "TE", "FB")


def _upgrade_player_cards(conn):
    """An early version keyed player_cards by player only (one row per player). Rebuild it keyed by player and team."""
    pk = [r[1] for r in conn.execute("PRAGMA table_info(player_cards)").fetchall() if r[5]]
    if pk and "team" not in pk:
        from nfl_market.db import SCHEMA
        conn.execute("DROP TABLE player_cards")
        conn.executescript(SCHEMA)


def save_player_cards(conn, season, p):
    """Season totals and headshot link for each skill-position player (nflverse data), for the site's player cards.
    Totals are kept per team, so a player who changed teams gets one card per team, each with only that team's games."""
    _upgrade_player_cards(conn)
    sub = p[p.position.isin(CARD_POSITIONS)].sort_values("week")
    cols = {"passing_yards": "pass_yds", "passing_tds": "pass_td", "passing_interceptions": "interceptions",
            "rushing_yards": "rush_yds", "rushing_tds": "rush_td", "receptions": "receptions",
            "targets": "targets", "receiving_yards": "rec_yds", "receiving_tds": "rec_td"}
    have = [c for c in cols if c in sub.columns]
    agg = sub.groupby(["player_id", "team"]).agg(
        player=("player_display_name", "last"), position=("position", "last"),
        headshot_url=("headshot_url", "last"), games=("week", "nunique"),
        **{cols[c]: (c, "sum") for c in have}).reset_index()
    for c in cols.values():
        if c not in agg.columns:
            agg[c] = 0
    conn.execute("DELETE FROM player_cards WHERE season=?", (season,))
    conn.executemany("INSERT INTO player_cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     [(season, r.player_id, r.player, r.team, r.position,
                       r.headshot_url if isinstance(r.headshot_url, str) else None, int(r.games),
                       float(r.pass_yds), int(r.pass_td), int(r.interceptions), float(r.rush_yds), int(r.rush_td),
                       int(r.receptions), int(r.targets), float(r.rec_yds), int(r.rec_td)) for r in agg.itertuples()])


def pull_team_stats(conn, season):
    t = nfl.load_team_stats([season]).to_pandas()
    t = t[t.season_type == "REG"].copy()
    t["plays"] = t.attempts + t.carries + t.sacks_suffered
    t["epa"] = t.passing_epa + t.rushing_epa
    opp = t[["game_id", "team", "plays", "epa", "passing_yards", "rushing_yards"]].rename(
        columns={"team": "opponent_team", "plays": "o_plays", "epa": "o_epa",
                 "passing_yards": "o_pass", "rushing_yards": "o_rush"})
    t = t.merge(opp, on=["game_id", "opponent_team"], how="left")
    agg = t.groupby("team").agg(games=("week", "nunique"), plays=("plays", "sum"), epa=("epa", "sum"),
                                o_plays=("o_plays", "sum"), o_epa=("o_epa", "sum"),
                                pass_yds=("passing_yards", "sum"), rush_yds=("rushing_yards", "sum"),
                                o_pass=("o_pass", "sum"), o_rush=("o_rush", "sum"))
    g = pd.read_sql("""SELECT home_team, away_team, home_score, away_score FROM nfl_games
                       WHERE season=? AND game_type='REG' AND home_score IS NOT NULL""", conn, params=(season,))
    rec = {}
    for r in g.itertuples():
        for team, pf, pa in ((r.home_team, r.home_score, r.away_score), (r.away_team, r.away_score, r.home_score)):
            d = rec.setdefault(team, dict(w=0, l=0, ti=0, pf=0, pa=0, n=0))
            d["n"] += 1; d["pf"] += pf; d["pa"] += pa
            d["w" if pf > pa else "l" if pf < pa else "ti"] += 1
    agg["off_epa_play"] = agg.epa / agg.plays
    agg["def_epa_play"] = agg.o_epa / agg.o_plays
    agg["off_rank"] = agg.off_epa_play.rank(ascending=False, method="min").astype(int)
    agg["def_rank"] = agg.def_epa_play.rank(ascending=True, method="min").astype(int)
    conn.execute("DELETE FROM team_stats WHERE season=?", (season,))
    for team, r in agg.iterrows():
        d = rec.get(team, dict(w=0, l=0, ti=0, pf=0, pa=0, n=0)); n = max(d["n"], 1)
        conn.execute("INSERT INTO team_stats VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (season, team, int(r.games), d["w"], d["l"], d["ti"], d["pf"] / n, d["pa"] / n,
                      float(r.off_epa_play), float(r.def_epa_play), float(r.pass_yds / r.games),
                      float(r.rush_yds / r.games), float(r.o_pass / r.games), float(r.o_rush / r.games),
                      int(r.off_rank), int(r.def_rank)))
    conn.commit()
    print(f"team stats saved for {season}: {len(agg)} teams")


def build_report_card(conn, first_test_season=2020):
    """Walk-forward with model v2 (the model the app uses): for each season, train on earlier seasons only
    (from TRAIN_FROM), test on that season's regular-season games. Same JSON layout as before."""
    from nfl_market.research.hypothesis_lab import TRAIN_FROM
    from nfl_market.research.model_v2 import build_v2, fit_predict
    last = conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    d = build_v2(int(last))
    df = d[d.valid & (d.game_type == "REG")]
    seasons, preds = [], []
    for s in sorted(df.season.unique()):
        if s < first_test_season:
            continue
        tr, te = df[(df.season < s) & (df.season >= TRAIN_FROM)], df[df.season == s]
        p = fit_predict("v2_logit", tr, te)
        y = te.y.values
        vegas = te.mkt.values
        seasons.append({"season": int(s), "games": int(len(te)),
                        "model_brier": float(np.mean((p - y) ** 2)), "model_acc": float(np.mean((p > .5) == (y > .5))),
                        "vegas_brier": float(np.mean((vegas - y) ** 2)),
                        "vegas_acc": float(np.mean((vegas > .5) == (y > .5))),
                        "home_rate": float(y.mean())})
        preds.append(pd.DataFrame({"p": p, "y": y}))
    allp = pd.concat(preds)
    bins = [0, .3, .4, .5, .6, .7, 1.0001]
    allp["bin"] = pd.cut(allp.p, bins, right=False)
    cal = [{"label": f"{int(b.left*100)}-{min(int(b.right*100),100)}%", "n": int(len(g)),
            "avg_pred": float(g.p.mean()), "actual": float(g.y.mean())}
           for b, g in allp.groupby("bin", observed=True) if len(g)]
    tot = sum(x["games"] for x in seasons)
    summary = {"games": tot,
               "model_brier": sum(x["model_brier"] * x["games"] for x in seasons) / tot,
               "vegas_brier": sum(x["vegas_brier"] * x["games"] for x in seasons) / tot,
               "model_acc": sum(x["model_acc"] * x["games"] for x in seasons) / tot,
               "vegas_acc": sum(x["vegas_acc"] * x["games"] for x in seasons) / tot}
    conn.execute("INSERT OR REPLACE INTO report_card VALUES ('walk_forward', ?)",
                 (json.dumps({"seasons": seasons, "calibration": cal, "summary": summary}),))
    conn.commit()
    print(f"report card saved: {len(seasons)} seasons, {tot} games; "
          f"model Brier {summary['model_brier']:.4f} vs Vegas {summary['vegas_brier']:.4f}")


def main(season=None):
    conn = connect()
    season = season or conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    pull_team_stats(conn, season)
    pull_defense_and_players(conn, season)
    build_report_card(conn)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
