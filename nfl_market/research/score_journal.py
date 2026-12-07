"""Grade predictions_journal.csv against what actually happened.

    python -m nfl_market.research.score_journal --template            # writes actuals_template.csv (fill in the box-score numbers)
    python -m nfl_market.research.score_journal --actuals actuals.csv # fills actual/result, writes journal_scored.csv + journal_report.md

Rules (written before the game, so nobody can fudge them afterward):
  * probability rows: actual is 1 (happened) or 0. Score = Brier (p-y)^2. A coin flip (always 50%) scores 0.25; lower is better.
  * range rows: actual is a number. 'hit' = actual inside the 80% range. A calibrated forecaster hits about 80%.
  * Rows logged AFTER kickoff are labeled 'in-game' and reported separately: they are weaker evidence.
  * Everything is graded, including misses. Rows with no actual stay 'ungraded' and are counted, not hidden.
  * Derived items (Houston wins, total, margin, parlays...) are computed from the plain box-score numbers
    so you only type what is on the stat sheet.
"""
import argparse
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from nfl_market.paths import DATA

JOURNAL = str(DATA / "predictions_journal.csv")
PARLAYS = {  # parlay row prefix -> legs (item names after derivation)
    "PARLAY HOU A": ["Houston wins", "Total under 38.5"],
    "PARLAY HOU B": ["Houston wins", "Stroud 2+ passing TDs"],
    "PARLAY PIT A": ["Pittsburgh wins", "Total under 38.5"],
    "PARLAY PIT B": ["Pittsburgh wins", "Pittsburgh team rush over 100.5"],
    "PARLAY 4-LEG": ["Total under 38.5", "At least one interception by either team",
                     "Pittsburgh team rush over 100.5", "Game decided by 8 or fewer"],
}
BOX_SCORE_ITEMS = ["Houston points", "Pittsburgh points", "Stroud passing yards", "Stroud rushing yards",
                   "Stroud 2+ passing TDs", "Stroud throws 1+ interception", "Stroud sacked 3+ times",
                   "Rudolph pass attempts", "Rudolph passing yards", "Rudolph throws 1+ TD", "Rudolph throws 1+ interception",
                   "Pittsburgh team rushing yards", "Houston team rushing yards",
                   "At least one interception by either team", "Any defensive or special teams TD",
                   "Collins receptions", "Collins receiving yards", "Collins anytime TD", "Dell receiving yards",
                   "Montgomery rushing yards", "Montgomery anytime TD", "Warren rushing yards", "Warren anytime TD",
                   "Dowdle rushing yards", "Dowdle anytime TD", "Metcalf receiving yards", "Metcalf anytime TD",
                   "Bernard receiving yards", "Freiermuth receiving yards"]


def derive(a: dict) -> dict:
    """Fill in items that follow from other items. Existing values are never overwritten."""
    a = dict(a)
    hp, pp = a.get("Houston points"), a.get("Pittsburgh points")
    if hp is not None and pp is not None:
        a.setdefault("Houston margin of victory (pts)", hp - pp)
        a.setdefault("Total points", hp + pp)
        a.setdefault("Houston wins", float(hp > pp))
    if "Houston wins" in a:
        a.setdefault("Pittsburgh wins", 1.0 - a["Houston wins"])
    if "Houston margin of victory (pts)" in a:
        a.setdefault("Game decided by 8 or fewer", float(abs(a["Houston margin of victory (pts)"]) <= 8))
    if "Total points" in a:
        a.setdefault("Total under 38.5", float(a["Total points"] < 38.5))
    if "Pittsburgh team rushing yards" in a:
        a.setdefault("Pittsburgh team rush over 100.5", float(a["Pittsburgh team rushing yards"] > 100.5))
    return a


def parlay_outcomes(a: dict) -> dict:
    out = {}
    for key, legs in PARLAYS.items():
        if all(l in a for l in legs):
            out[key] = float(all(a[l] >= 0.5 for l in legs))
    return out


def lookup(item, a, parl):
    if item.startswith("PARLAY"):
        return parl.get(item.split(":")[0].strip())
    return a.get(item.strip()) if item.strip() in a else next((v for k, v in a.items() if item.startswith(k[:30])), None)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def phase(row, kickoff_marker="LIVE"):
    t = str(row.logged_at)
    if row.who != "Claude" and t == "nan":
        return "pregame"          # Lauren's picks: pregame by agreement, entered before kickoff
    return "in-game" if kickoff_marker in t else "pregame"


def grade(journal: pd.DataFrame, actuals: dict) -> pd.DataFrame:
    a = derive(actuals); parl = parlay_outcomes(a)
    j = journal.copy()
    j["phase"] = j.apply(phase, axis=1)
    j["actual"] = j.apply(lambda r: lookup(r["item"], a, parl) if pd.isna(r["actual"]) else r["actual"], axis=1)
    res = []
    for r in j.itertuples():
        if pd.isna(r.actual) or pd.isna(r.estimate):
            res.append("ungraded"); continue
        if r.type == "probability":
            res.append("happened" if r.actual >= 0.5 else "did not happen")
        else:
            res.append("hit" if r.low_80 <= r.actual <= r.high_80 else "miss")
    j["result"] = res
    return j


def summarize(j: pd.DataFrame) -> str:
    L = ["# Prediction journal report\n"]
    g = j[j.result != "ungraded"]
    L.append(f"{len(g)} of {len(j)} rows graded ({(j.result == 'ungraded').sum()} ungraded).\n")
    pr = g[g.type == "probability"].copy()
    if len(pr):
        pr["brier"] = (pr.estimate - pr.actual) ** 2
        L += ["## Probabilities (Brier score, lower is better; always-50% scores 0.250)\n",
              "| Who | Phase | Rows | Brier | vs coin flip |", "|---|---|---|---|---|"]
        for (who, ph), d in pr.groupby(["who", "phase"]):
            L.append(f"| {who} | {ph} | {len(d)} | {d.brier.mean():.3f} | {d.brier.mean() - 0.25:+.3f} |")
        nonp = pr[~pr["item"].str.startswith("PARLAY")]
        if len(nonp):
            L.append(f"\nExcluding parlays: Brier {nonp.brier.mean():.3f} on {len(nonp)} rows. "
                     "Parlay rows are each ONE yes/no event, so they are noisy; judge them in the aggregate only.\n")
        # reliability in coarse bins
        bins = pd.cut(pr.estimate, [0, .25, .5, .75, 1.0])
        L += ["\nCalibration (said vs happened):\n", "| Said | Rows | Said (avg) | Happened |", "|---|---|---|---|"]
        for b, d in pr.groupby(bins, observed=True):
            L.append(f"| {b} | {len(d)} | {d.estimate.mean():.0%} | {d.actual.mean():.0%} |")
    rg = g[g.type == "range"]
    if len(rg):
        L += ["\n## 80% ranges (a calibrated forecaster hits about 80%)\n",
              "| Who | Phase | Rows | Hit | Hit rate | 95% interval on the rate |", "|---|---|---|---|---|---|"]
        for (who, ph), d in rg.groupby(["who", "phase"]):
            k = int((d.result == "hit").sum()); lo, hi = wilson(k, len(d))
            L.append(f"| {who} | {ph} | {len(d)} | {k} | {k / len(d):.0%} | {lo:.0%} to {hi:.0%} |")
        miss = rg[rg.result == "miss"]
        if len(miss):
            L += ["\nMisses (the interesting rows):\n"] + [
                f"- {r.who}: {r['item']} said {r.low_80:g} to {r.high_80:g}, actual {r.actual:g}" for _, r in miss.iterrows()]
        wide = ((rg.high_80 - rg.low_80) / rg.estimate.abs().clip(lower=1)).median()
        L.append(f"\nMedian range width is {wide:.0%} of the point estimate. Hitting 80% with very wide ranges is easy; "
                 "the goal is to hit about 80% with ranges as tight as possible.")
    both = g[g.who.isin(["Claude", "Lauren"])]
    shared = both.groupby("item").who.nunique()
    shared = shared[shared == 2].index
    if len(shared):
        L += ["\n## Head to head on shared questions\n", "| Item | Actual | Claude | Lauren | Closer |", "|---|---|---|---|---|"]
        for it in shared:
            c = both[(both["item"] == it) & (both.who == "Claude")].iloc[0]; l = both[(both["item"] == it) & (both.who == "Lauren")].iloc[0]
            closer = "Claude" if abs(c.estimate - c.actual) < abs(l.estimate - l.actual) else "Lauren" if abs(l.estimate - l.actual) < abs(c.estimate - c.actual) else "tie"
            L.append(f"| {it} | {c.actual:g} | {c.estimate:g} | {l.estimate:g} | {closer} |")
    L.append("\nSmall samples: one game cannot show skill. Use this as a template, then keep logging every week; "
             "skill shows up over dozens of games, not one night.")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", default=JOURNAL)
    ap.add_argument("--actuals", help="CSV with columns item,actual")
    ap.add_argument("--template", action="store_true")
    args = ap.parse_args()
    if args.template:
        pd.DataFrame({"item": BOX_SCORE_ITEMS, "actual": ""}).to_csv(DATA / "actuals_template.csv", index=False)
        print("wrote data/actuals_template.csv: fill in 'actual' (numbers; 1/0 for yes/no items). Blank rows stay ungraded.")
        return
    journal = pd.read_csv(args.journal)
    ac = pd.read_csv(args.actuals).dropna(subset=["actual"])
    actuals = {r["item"].strip(): float(r["actual"]) for _, r in ac.iterrows()}
    scored = grade(journal, actuals)
    scored.drop(columns="phase").to_csv(DATA / "journal_scored.csv", index=False)
    (DATA / "journal_report.md").write_text(summarize(scored))
    print((DATA / "journal_report.md").read_text())


if __name__ == "__main__":
    main()
