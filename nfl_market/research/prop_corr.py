"""How strongly does a player's stat line move with the game's margin and total?  (measured, not guessed)

For each player we z-score a stat across his own games, then correlate it (Spearman) with the game total and with his team's
margin. Doing it WITHIN player matters: a star always has big yardage, but that says nothing about game script. What the
parlay engine needs is: given THIS player, when the game is higher scoring or his team is winning, does his stat rise?

    python -m nfl_market.research.prop_corr     # writes experiments/prop_corr.csv and prints the table used by the engine
"""
import numpy as np
import pandas as pd

from nfl_market.paths import EXPERIMENTS

# stat, position group, minimum volume that counts as a real game for that player
SPECS = [("qb_pass_yds", "QB", "passing_yards", ("attempts", 15)), ("qb_pass_tds", "QB", "passing_tds", ("attempts", 15)),
         ("rb_rush_yds", "RB", "rushing_yards", ("carries", 8)), ("rb_rec_yds", "RB", "receiving_yards", ("targets", 2)),
         ("wr_rec_yds", "WR", "receiving_yards", ("targets", 4)), ("wr_receptions", "WR", "receptions", ("targets", 4)),
         ("te_rec_yds", "TE", "receiving_yards", ("targets", 3)), ("skill_any_td", None, "any_td", ("touches", 4))]


def load():
    import nflreadpy as nfl
    ps = nfl.load_player_stats(list(range(2018, 2026))).to_pandas(); ps = ps[ps.season_type == "REG"].copy()
    ps["any_td"] = ((ps.rushing_tds.fillna(0) + ps.receiving_tds.fillna(0)) > 0).astype(float)
    ps["touches"] = ps.carries.fillna(0) + ps.receptions.fillna(0)
    s = nfl.load_schedules(list(range(2018, 2026))).to_pandas(); s = s[(s.game_type == "REG") & s.home_score.notna()]
    h = s.assign(team=s.home_team, tm=s.home_score - s.away_score, pts=s.home_score)
    a = s.assign(team=s.away_team, tm=s.away_score - s.home_score, pts=s.away_score)
    g = pd.concat([h, a])[["season", "week", "team", "tm", "pts", "total"]].rename(columns={"total": "gtotal"})
    g["gtotal"] = g.gtotal.fillna(0) if g.gtotal.isna().all() else g.gtotal
    return ps.merge(g, on=["season", "week", "team"])


def spearman(x, y):
    return float(pd.Series(x).rank().corr(pd.Series(y).rank()))


def measure(d, B=300, seed=0):
    rows = []
    for name, pos, stat, (vcol, vmin) in SPECS:
        x = d[(d.position == pos) if pos else d.position.isin(["RB", "WR", "TE"])]
        x = x[x[vcol].fillna(0) >= vmin].copy()
        cnt = x.groupby("player_id")[stat].transform("count"); x = x[cnt >= 12]
        sd = x.groupby("player_id")[stat].transform("std"); x = x[sd > 0]
        x["z"] = (x[stat] - x.groupby("player_id")[stat].transform("mean")) / x.groupby("player_id")[stat].transform("std")
        tot = x.pts + (x.pts - x.tm)                             # game total = own points + opponent points
        rm, rt = spearman(x.z, x.tm), spearman(x.z, tot)
        rng = np.random.default_rng(seed); n = len(x); zi, tmi, toti = x.z.values, x.tm.values, tot.values
        bm, bt = [], []
        for _ in range(B):
            i = rng.integers(0, n, n); bm.append(spearman(zi[i], tmi[i])); bt.append(spearman(zi[i], toti[i]))
        rows.append({"prop": name, "player_games": n, "rho_margin": rm, "rho_margin_lo": np.percentile(bm, 2.5), "rho_margin_hi": np.percentile(bm, 97.5),
                     "rho_total": rt, "rho_total_lo": np.percentile(bt, 2.5), "rho_total_hi": np.percentile(bt, 97.5)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    t = measure(load()); EXPERIMENTS.mkdir(exist_ok=True); t.to_csv(EXPERIMENTS / "prop_corr.csv", index=False)
    with pd.option_context("display.width", 200, "display.float_format", "{:+.3f}".format):
        print(t.to_string(index=False))
