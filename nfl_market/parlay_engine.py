"""Parlay engine: price any combination of legs from ONE simulated game, so correlation is measured, not assumed.

How it works
  1. History gives us how far real games landed from their betting lines: residuals (margin - spread, total - total line).
     We resample those PAIRS, which keeps the real shape (3s and 7s, blowouts) and the real link between margin and total.
  2. Each simulated game = today's spread and total + one historical residual pair. From it we read home points, away points,
     margin and total, so a moneyline, a spread, a total and a team total all come from the SAME simulated game.
  3. A combination wins when every leg wins in the same simulated game. Multiplying leg probabilities would ignore that
     the legs share one game; this does not.
  4. Player props join through a Gaussian copula: a marginal chance plus how strongly the stat moves with the game's
     margin and total (see prop_corr.py for the measured numbers).

Payout is what a book pays if it prices the legs as independent (the product of the odds). Real same-game-parlay prices
shave that, so `ev_if_independent_pct` is an UPPER BOUND for a same-game ticket (the closer `payout_x` is to `fair_x`, the less room there is). Across different games the legs really are independent.

    python -m nfl_market.parlay_engine HOU PIT        # leg library and best combinations for an upcoming game in your database
"""
import itertools
import sys
import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata

STD_PRICE = 110 / 210      # a -110 line: cost 0.5238 per $1 of payout, decimal odds 1.909
N_SIMS = 100_000


@dataclass(frozen=True)
class Leg:
    kind: str                 # 'ml' | 'spread' | 'total' | 'team_total' | 'prop'
    team: str | None = None   # 'home' | 'away' (ml, spread, team_total, and which team a prop belongs to)
    side: str | None = None   # 'over' | 'under' (total, team_total, prop)
    line: float | None = None  # spread: points the team gives (-2.5) or gets (+2.5); totals: the number
    price: float = STD_PRICE  # cost per $1 of payout (0-1); decimal odds = 1 / price
    label: str = ""
    p: float | None = None    # prop only: marginal chance the prop wins
    rho_margin: float = 0.0   # prop only: correlation with the prop team's margin of victory (over side)
    rho_total: float = 0.0    # prop only: correlation with the game total (over side)

    @property
    def market(self):
        return (self.kind, self.team if self.kind in ("team_total",) else (self.label if self.kind == "prop" else None))

    def name(self, home="HOME", away="AWAY"):
        t = {"home": home, "away": away}.get(self.team, "")
        if self.label:
            return self.label
        if self.kind == "ml":
            return f"{t} ML"
        if self.kind == "spread":
            return f"{t} {self.line:+g}"
        if self.kind == "total":
            return f"{self.side.title()} {self.line:g}"
        if self.kind == "team_total":
            return f"{t} team total {self.side} {self.line:g}"
        return self.kind


# ---------------------------------------------------------------------------------------------- simulation
class Pool:
    """Historical (margin - spread, total - total line) pairs."""
    def __init__(self, e_m, e_t):
        self.e_m, self.e_t = np.asarray(e_m, float), np.asarray(e_t, float)

    @classmethod
    def from_games(cls, df, before_season=None):
        d = df.dropna(subset=["home_score", "away_score", "spread_line", "total_line"])
        if "game_type" in d:
            d = d[d.game_type == "REG"]
        if before_season is not None:
            d = d[d.season < before_season]
        return cls((d.home_score - d.away_score) - d.spread_line, (d.home_score + d.away_score) - d.total_line)

    def __len__(self):
        return len(self.e_m)


class Sim:
    def __init__(self, spread_home, total, pool, n=N_SIMS, seed=0):
        """spread_home > 0 means the home team is favored by that many points (nflverse convention)."""
        rng = np.random.default_rng(seed)
        i = rng.integers(0, len(pool), n)
        stoch = lambda x: np.floor(x + rng.random(len(x)))             # unbiased rounding to whole points
        self.margin = stoch(spread_home + pool.e_m[i])
        self.total = np.maximum(stoch(total + pool.e_t[i]), 0)
        self.home, self.away = (self.total + self.margin) / 2, (self.total - self.margin) / 2
        self.n, self.seed = n, seed
        self.zm = norm.ppf((rankdata(self.margin) - .5) / n)
        self.zt = norm.ppf((rankdata(self.total) - .5) / n)
        self.c_mt = float(np.corrcoef(self.zm, self.zt)[0, 1])
        self._noise = {}

    @classmethod
    def from_result(cls, margin, total):
        """A one-game 'simulation' holding a real final score, so legs can be settled with the same code."""
        o = cls.__new__(cls)
        o.margin, o.total = np.array([float(margin)]), np.array([float(total)])
        o.home, o.away = (o.total + o.margin) / 2, (o.total - o.margin) / 2
        o.n, o.seed, o.zm, o.zt, o.c_mt, o._noise = 1, 0, np.zeros(1), np.zeros(1), 0.0, {}
        return o

    def _eps(self, label):
        if label not in self._noise:
            self._noise[label] = np.random.default_rng(zlib.crc32(label.encode()) ^ self.seed).standard_normal(self.n)
        return self._noise[label]

    def outcome(self, leg):
        """(win, push) boolean arrays for one leg."""
        m, t = self.margin, self.total
        if leg.kind == "ml":
            x = m if leg.team == "home" else -m
            return x > 0, x == 0
        if leg.kind == "spread":
            x = (m if leg.team == "home" else -m) + leg.line
            return x > 0, x == 0
        if leg.kind == "total":
            return (t > leg.line, t == leg.line) if leg.side == "over" else (t < leg.line, t == leg.line)
        if leg.kind == "team_total":
            x = self.home if leg.team == "home" else self.away
            return (x > leg.line, x == leg.line) if leg.side == "over" else (x < leg.line, x == leg.line)
        if leg.kind == "prop":
            sgn = 1.0 if leg.team in (None, "home") else -1.0
            a, b = sgn * leg.rho_margin, leg.rho_total
            var = a * a + b * b + 2 * a * b * self.c_mt
            if var > 0.98:
                raise ValueError("prop correlations too large")
            z = a * self.zm + b * self.zt + np.sqrt(1 - var) * self._eps(leg.label)
            z = z / np.sqrt(var + (1 - var))
            return z > norm.ppf(1 - leg.p), np.zeros(self.n, bool)
        raise ValueError(leg.kind)


# ---------------------------------------------------------------------------------------------- pricing
def price_combo(sim, legs):
    outs = [sim.outcome(l) for l in legs]
    wins = np.logical_and.reduce([w for w, _ in outs])
    no_loss = np.logical_and.reduce([w | p for w, p in outs])
    mult = np.ones(sim.n)
    for l, (w, p) in zip(legs, outs):
        mult *= np.where(w, 1 / l.price, np.where(p, 1.0, 0.0))
    probs = [float(w.mean()) for w, _ in outs]
    joint = float(wins.mean()); naive = float(np.prod(probs))
    return {"joint_p": joint, "naive_p": naive, "lift": joint / naive if naive else float("nan"), "p_no_loss": float(no_loss.mean()),
            "payout_x": float(np.prod([1 / l.price for l in legs])), "fair_x": 1 / joint if joint else float("inf"),
            "ev_if_independent_pct": float(mult.mean() - 1) * 100}


def _redundant(sim, legs):
    """True if some leg is implied by the others (adds payout but no risk), e.g. home -2.5 and home ML."""
    outs = [sim.outcome(l)[0] for l in legs]
    for i in range(len(legs)):
        rest = np.logical_and.reduce([o for j, o in enumerate(outs) if j != i])
        if not (rest & ~outs[i]).any():
            return True
    return False


def build_parlays(sim, legs, min_legs=2, max_legs=4, top=25, sort="ev_if_independent_pct", min_joint=0.0, home="HOME", away="AWAY"):
    rows = []
    for k in range(min_legs, max_legs + 1):
        for combo in itertools.combinations(legs, k):
            keys = [l.market for l in combo]
            if len(set(keys)) < len(keys):
                continue                                   # one leg per market
            if _redundant(sim, combo):
                continue
            r = price_combo(sim, combo)
            if r["joint_p"] <= min_joint:                   # drops impossible combinations too
                continue
            rows.append({"legs": " + ".join(l.name(home, away) for l in combo), "n_legs": k, **r})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values(sort, ascending=False).head(top).reset_index(drop=True)


# ---------------------------------------------------------------------------------------------- player props
# Measured on 2018-2025 player-games (python -m nfl_market.research.prop_corr): within-player Spearman correlation of the stat
# with (his team's margin, the game total), converted to the Gaussian-copula scale with 2*sin(pi*rho/6). Experiments/prop_corr.csv has intervals.
def _g(rho_s):
    return 2 * np.sin(np.pi * rho_s / 6)


PROP_RHO = {   # preset: (rho_margin, rho_total) for the OVER side
    "qb_pass_yds": (_g(.079), _g(.372)), "qb_pass_tds": (_g(.285), _g(.498)), "rb_rush_yds": (_g(.234), _g(.097)),
    "rb_rec_yds": (_g(.025), _g(.081)), "wr_rec_yds": (_g(.093), _g(.185)), "wr_receptions": (_g(.038), _g(.132)),
    "te_rec_yds": (_g(.030), _g(.147)), "skill_any_td": (_g(.142), _g(.182)),
}


def prop_leg(preset, team, p, label, price=STD_PRICE, side="over"):
    """A player prop whose MARGINAL chance `p` you supply (from a line, a projection, or your own number); the engine supplies how
    it moves with the game. side='under' flips both the chance and the direction of the correlations."""
    rm, rt = PROP_RHO[preset]
    if side == "under":
        p, rm, rt = 1 - p, -rm, -rt
    return Leg("prop", team, side, price=price, label=label, p=p, rho_margin=rm, rho_total=rt)


# ---------------------------------------------------------------------------------------------- leg library
def american_to_price(ml):
    return -ml / (-ml + 100) if ml < 0 else 100 / (ml + 100)


def legs_for_game(spread_home, total, home_ml=None, away_ml=None, price=STD_PRICE):
    """The standard menu a book offers for one game: ML, spread, total, team totals."""
    half = lambda x: np.floor(x) + .5
    legs = []
    if home_ml is not None and away_ml is not None:
        legs += [Leg("ml", "home", price=american_to_price(home_ml)), Leg("ml", "away", price=american_to_price(away_ml))]
    s = float(spread_home)
    legs += [Leg("spread", "home", line=-s, price=price), Leg("spread", "away", line=s, price=price),
             Leg("total", side="over", line=float(total), price=price), Leg("total", side="under", line=float(total), price=price)]
    for team, pts in (("home", (total + s) / 2), ("away", (total - s) / 2)):
        for side in ("over", "under"):
            legs.append(Leg("team_total", team, side, half(pts), price=price))
    return legs


def main(away, home):
    from nfl_market.db import connect
    conn = connect()
    hist = pd.read_sql_query("SELECT season, game_type, home_score, away_score, spread_line, total_line FROM nfl_games", conn)
    g = conn.execute("""SELECT spread_line, total_line, home_moneyline, away_moneyline, gameday FROM nfl_games
                        WHERE home_team=? AND away_team=? AND home_score IS NULL ORDER BY gameday LIMIT 1""", (home, away)).fetchone()
    if not g or g[0] is None:
        sys.exit(f"No upcoming {away}@{home} game with a spread in your database. Run nfl_pull first.")
    pool = Pool.from_games(hist); sim = Sim(g[0], g[1], pool)
    print(f"{away} @ {home} {g[4]}: spread {home} {-g[0]:+g}, total {g[1]:g}. Simulated from {len(pool)} historical games.\n")
    out = build_parlays(sim, legs_for_game(g[0], g[1], g[2], g[3]), home=home, away=away, top=15)
    with pd.option_context("display.width", 200, "display.max_colwidth", 70, "display.float_format", "{:.3f}".format):
        print(out[["legs", "joint_p", "naive_p", "lift", "payout_x", "fair_x", "ev_if_independent_pct"]].to_string(index=False))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python -m nfl_market.parlay_engine AWAY HOME   (e.g. HOU PIT order: away then home)")
    main(sys.argv[1], sys.argv[2])
