"""Does the simulator predict COMBINATIONS better than multiplying probabilities?  (walk-forward, real games)

For every game 2012-2025 we build the standard menu of legs from that game's closing lines, price every valid 2-4 leg same-game
combination two ways, and score each against what actually happened:
    sim:    joint chance from the residual simulation (uses only seasons BEFORE the game)
    naive:  product of each leg's chance (what you get if you treat legs as independent)
Both use identical leg probabilities, so any difference is purely how correlation is handled.
Brier score, lower is better; the interval is a paired bootstrap over games.

    python -m nfl_market.research.parlay_validation
"""
import itertools
import time

import numpy as np
import pandas as pd

from nfl_market.paths import EXPERIMENTS
from nfl_market.parlay_engine import Pool, Sim, _redundant, legs_for_game
from nfl_market.research.calibration import log

N_SIMS, FIRST, LAST = 20_000, 2012, 2025


def load():
    import nflreadpy as nfl
    s = nfl.load_schedules(list(range(2006, LAST + 1))).to_pandas()
    return s[(s.game_type == "REG") & s.home_score.notna() & s.spread_line.notna() & s.total_line.notna()].reset_index(drop=True)


def game_rows(g, sim, legs, max_legs=3):
    """Per-combination (sim joint, naive joint, actual) for one game."""
    marg = [float(sim.outcome(l)[0].mean()) for l in legs]
    real = Sim.from_result(g.home_score - g.away_score, g.home_score + g.away_score)
    won = [bool(real.outcome(l)[0][0]) for l in legs]
    rows = []
    for k in range(2, max_legs + 1):
        for idx in itertools.combinations(range(len(legs)), k):
            combo = [legs[i] for i in idx]
            if len({l.market for l in combo}) < k or _redundant(sim, combo):
                continue
            joint = float(np.logical_and.reduce([sim.outcome(l)[0] for l in combo]).mean())
            rows.append((k, joint, float(np.prod([marg[i] for i in idx])), float(all(won[i] for i in idx))))
    return rows


def run():
    s = load(); t0 = time.time(); per_game, allrows = [], []
    for season in range(FIRST, LAST + 1):
        pool = Pool.from_games(s, before_season=season)
        for gi, g in s[s.season == season].iterrows():
            ml_h, ml_a = (g.home_moneyline, g.away_moneyline) if pd.notna(g.home_moneyline) and pd.notna(g.away_moneyline) else (None, None)
            legs = legs_for_game(g.spread_line, g.total_line, ml_h, ml_a)
            sim = Sim(g.spread_line, g.total_line, pool, n=N_SIMS, seed=gi)
            rows = game_rows(g, sim, legs)
            if not rows:
                continue
            r = np.array(rows)
            per_game.append((season, ((r[:, 1] - r[:, 3]) ** 2).mean(), ((r[:, 2] - r[:, 3]) ** 2).mean()))
            allrows.append(np.column_stack([np.full(len(r), season), r]))
    A = np.vstack(allrows); pg = pd.DataFrame(per_game, columns=["season", "sim", "naive"])
    d = (pg.naive - pg.sim).values                                  # > 0: sim better
    rng = np.random.default_rng(0); boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
    lift = A[:, 2] / np.clip(A[:, 3], 1e-9, None)
    lines = [f"{len(pg)} games, seasons {FIRST}-{LAST}, {len(A)} same-game combinations (2-3 legs). Pool = earlier seasons only. Ran in {time.time() - t0:.0f}s.\n",
             "| | Brier (lower is better) |", "|---|---|", f"| Simulation | {pg.sim.mean():.5f} |", f"| Multiply the odds | {pg.naive.mean():.5f} |", "",
             f"Simulation better by {d.mean():.5f} (95% {np.percentile(boots, 2.5):.5f} to {np.percentile(boots, 97.5):.5f}) per combination, averaged over games.", "",
             "Where correlation matters most, by how much the simulation says the legs move together (lift = joint / product):\n",
             "| Lift bucket | Combos | Actually hit | Simulation said | Multiplying said |", "|---|---|---|---|---|"]
    for lo, hi in [(0, .8), (.8, .95), (.95, 1.05), (1.05, 1.3), (1.3, 1.7), (1.7, 99)]:
        m = (lift >= lo) & (lift < hi)
        if m.sum() >= 20:
            lines.append(f"| {lo:g} to {hi:g} | {int(m.sum())} | {A[m, 4].mean():.1%} | {A[m, 2].mean():.1%} | {A[m, 3].mean():.1%} |")
    EXPERIMENTS.mkdir(exist_ok=True); log(EXPERIMENTS / "LOG.md", "Parlay simulator validation", lines)
    print("\n".join(lines))


if __name__ == "__main__":
    run()
