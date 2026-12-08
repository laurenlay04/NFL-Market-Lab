"""My real bets: a plain record of bets actually placed (singles and multi-leg combos), kept apart from the
hash-chained model ledger so real money never mixes with the paper forecasts.

Two tracked CSV files, edited by hand (or by Claude from a bet-slip screenshot):
    data/bets.csv      one row per bet: stake, max payout, what it paid, won/lost/pending/void
    data/bet_legs.csv  one row per leg of a bet: player, stat, line, yes/no side, hit/miss

    python -m nfl_market.bets            # print the summary
"""
import json
import sys

import pandas as pd

from nfl_market.paths import DATA

BETS = DATA / "bets.csv"
LEGS = DATA / "bet_legs.csv"
RESULTS = {"won", "lost", "pending", "void"}


def load(bets_path=None, legs_path=None):
    bets_path, legs_path = bets_path or BETS, legs_path or LEGS
    bets = pd.read_csv(bets_path, dtype={"bet_id": str, "platform_ref": str}) if bets_path.exists() else pd.DataFrame()
    legs = pd.read_csv(legs_path, dtype={"bet_id": str}) if legs_path.exists() else pd.DataFrame()
    if len(bets):
        bad = set(bets.result) - RESULTS
        if bad:
            raise ValueError(f"unknown result in bets.csv: {sorted(bad)}")
    return bets, legs


def _block(b):
    staked, paid = float(b.stake.sum()), float(b.payout.sum())
    won = int((b.result == "won").sum())
    return {"bets": int(len(b)), "won": won, "lost": int((b.result == "lost").sum()),
            "staked": round(staked, 2), "returned": round(paid, 2), "profit": round(paid - staked, 2),
            "roi_pct": round((paid - staked) / staked * 100, 1) if staked else None,
            "win_rate": round(won / len(b), 3) if len(b) else None}


def summary(bets_path=None, legs_path=None):
    """Totals over settled bets, a split by bet type, per-leg hit rates by stat, and the bet list with its legs."""
    bets, legs = load(bets_path, legs_path)
    out = {"settled": None, "pending": 0, "by_kind": {}, "legs_by_stat": [], "bets": []}
    if bets.empty:
        return out
    settled = bets[bets.result.isin(["won", "lost"])]
    out["pending"] = int((bets.result == "pending").sum())
    out["settled"] = _block(settled)
    out["by_kind"] = {k: _block(g) for k, g in settled.groupby("kind")}
    if len(legs):
        done = legs[legs.result.isin(["hit", "miss"])]
        for stat, g in done.groupby("stat"):
            out["legs_by_stat"].append({"stat": stat, "legs": int(len(g)), "hit": int((g.result == "hit").sum()),
                                        "hit_rate": round(float((g.result == "hit").mean()), 3)})
    for r in bets.to_dict("records"):
        r = {k: (None if isinstance(v, float) and v != v else v) for k, v in r.items()}
        mine = legs[legs.bet_id == r["bet_id"]].sort_values("leg") if len(legs) else legs
        r["legs"] = json.loads(mine.to_json(orient="records")) if len(mine) else []
        r["implied_chance"] = round(r["stake"] / r["max_payout"], 4) if r.get("max_payout") else None
        out["bets"].append(r)
    return out


if __name__ == "__main__":
    s = summary()
    if not s["bets"]:
        sys.exit("no bets in data/bets.csv yet")
    t = s["settled"]
    print(f"{t['bets']} settled bets ({s['pending']} pending): staked ${t['staked']:.2f}, returned ${t['returned']:.2f}, "
          f"profit ${t['profit']:+.2f}, ROI {t['roi_pct']:+.1f}%")
    for k, b in s["by_kind"].items():
        print(f"  {k}: {b['won']}-{b['lost']}, profit ${b['profit']:+.2f}")
    for l in s["legs_by_stat"]:
        print(f"  legs, {l['stat']}: {l['hit']}/{l['legs']} hit")
