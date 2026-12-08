"""Load NFL schedules/results (with Vegas lines) plus injury-report features into SQLite.

Usage: python -m nfl_market.collect.nfl_pull 2018 2026
(nfl_data_py is archived; nflreadpy is its maintained replacement.)

Injury features are leak-free: the presumed starting QB is whoever started the most of
the team's previous 6 games, and is flagged if listed Out/Doubtful on THAT week's report.
"""
import sys
from collections import defaultdict, deque

import pandas as pd
import nflreadpy as nfl
from nfl_market.db import connect

COLS = ["game_id","season","week","game_type","gameday","home_team","away_team",
        "home_score","away_score","spread_line","total_line",
        "home_moneyline","away_moneyline","gametime"]
OUT = ("Out", "Doubtful")


def injury_features(sched, inj):
    inj = inj[inj.report_status.isin(OUT)]
    n_out = inj.groupby(["season", "week", "team"]).size().to_dict()
    qb_out = defaultdict(set)
    for r in inj[inj.position == "QB"].itertuples():
        qb_out[(r.season, r.week, r.team)].add(r.gsis_id)
    recent = defaultdict(lambda: deque(maxlen=6))        # team -> last 6 starting QB ids
    rows = {}
    for g in sched.sort_values(["gameday", "gametime", "game_id"]).itertuples():
        feats = {}
        for side, team, qb in (("home", g.home_team, g.home_qb_id), ("away", g.away_team, g.away_qb_id)):
            hist = recent[team]
            starter = max(set(hist), key=list(hist).count) if hist else None
            feats[f"{side}_qb_out"] = int(starter is not None and starter in qb_out.get((g.season, g.week, team), ()))
            feats[f"{side}_out_n"] = int(n_out.get((g.season, g.week, team), 0))
        # known only if that week has ANY report rows (including non-Out statuses)
        feats["inj_known"] = int((g.season, g.week) in all_weeks_any)
        rows[g.game_id] = feats
        for team, qb in ((g.home_team, g.home_qb_id), (g.away_team, g.away_qb_id)):
            if pd.notna(qb) and pd.notna(g.home_score):   # update only after the game was played
                recent[team].append(qb)
    return pd.DataFrame.from_dict(rows, orient="index").rename_axis("game_id").reset_index()


def main(start, end, save_from=None):
    """Pull seasons start..end. save_from: only write seasons >= this one (earlier seasons are still loaded so the
    "usual starting QB" history is right, but their stored rows are left untouched). Returns the number of rows saved."""
    years = list(range(start, end + 1))
    sched = nfl.load_schedules(years).to_pandas()
    inj_all = nfl.load_injuries(years).to_pandas()
    global all_weeks_any
    all_weeks_any = set(zip(inj_all.season, inj_all.week))
    feats = injury_features(sched, inj_all)
    df = sched.merge(feats, on="game_id", how="left")
    keep = [c for c in COLS if c in df.columns] + \
           ["home_qb_out", "away_qb_out", "home_out_n", "away_out_n", "inj_known"]
    df = df[keep]
    if save_from is not None:
        df = df[df.season >= save_from]
    conn = connect()
    conn.executemany(
        f"INSERT OR REPLACE INTO nfl_games ({','.join(keep)}) VALUES ({','.join('?'*len(keep))})",
        df.itertuples(index=False, name=None))
    conn.commit()
    print(f"Saved {len(df)} games ({start}-{end}); "
          f"{int(df.inj_known.sum())} with injury reports, "
          f"{int(((df.home_qb_out == 1) | (df.away_qb_out == 1)).sum())} with a starting QB out")
    return len(df)


if __name__ == "__main__":
    s, e = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (2018, 2025)
    main(s, e)
