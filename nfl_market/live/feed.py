"""Live game state from ESPN's public scoreboard (unofficial, free, a few seconds behind the broadcast).

The parser is deliberately tolerant: it returns None for anything it cannot read instead of guessing, and the logger keeps the raw
payload when the score changes. Before you trust a new game day, run `python -m nfl_market.live.feed --probe` and compare one
parsed line with the TV.

    python -m nfl_market.live.feed --probe        # prints every game now: state, clock, score, down and distance, ball position
"""
import re
import sys

import requests

URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
ESPN_TO_SCHED = {"WSH": "WAS", "LAR": "LA", "JAC": "JAX"}          # ESPN abbreviations -> nflverse
POSS = re.compile(r"^([A-Z]{2,3})\s+(\d{1,2})$")


def fix(abbr):
    return ESPN_TO_SCHED.get(abbr, abbr)


def clock_to_secs(display, period):
    """'4:32' in period 3 -> game seconds remaining (900 per quarter). None if unreadable or in overtime."""
    try:
        m, s = str(display).split(":"); left = int(m) * 60 + int(s)
    except (ValueError, AttributeError):
        return None
    return (4 - period) * 900 + left if 1 <= period <= 4 else None


def parse_event(ev):
    """One ESPN event -> dict of the game state, or None if it is not a readable, in-progress game."""
    try:
        comp = ev["competitions"][0]
        st = comp["status"] if "status" in comp else ev["status"]
        sides = {c["homeAway"]: c for c in comp["competitors"]}
        home, away = fix(sides["home"]["team"]["abbreviation"]), fix(sides["away"]["team"]["abbreviation"])
        out = {"espn_id": ev.get("id"), "date": str(ev.get("date", ""))[:10], "home": home, "away": away,
               "state": st["type"]["state"], "qtr": int(st.get("period", 0)),
               "home_score": int(sides["home"]["score"]), "away_score": int(sides["away"]["score"])}
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    out["secs"] = clock_to_secs(st.get("displayClock"), out["qtr"])
    sit = comp.get("situation") or {}
    out.update(offense=None, down=None, ydstogo=None, yardline_100=None, home_to=None, away_to=None)
    team_by_id = {sides[k]["team"].get("id"): fix(sides[k]["team"]["abbreviation"]) for k in sides}
    off = team_by_id.get(str(sit.get("possession"))) or team_by_id.get(sit.get("possession"))
    if off:
        out["offense"] = off
    try:
        out["down"] = int(sit["down"]) if sit.get("down") not in (None, -1) else None
        out["ydstogo"] = int(sit["distance"]) if sit.get("distance") is not None else None
    except (ValueError, TypeError):
        pass
    # ball position: 'PIT 29' means the ball is on PIT's own 29. Unambiguous, unlike a bare yardLine number.
    m = POSS.match(str(sit.get("possessionText") or sit.get("lastPlay", {}).get("text", "")).strip())
    if m and off:
        team, yd = fix(m.group(1)), int(m.group(2))
        out["yardline_100"] = float(100 - yd if team == off else yd)
    elif sit.get("yardLine") is not None and off:
        out["yardline_100"] = float(100 - int(sit["yardLine"]))         # fallback, assumes yardLine counts from the offense's own goal
        out["yardline_assumed"] = True
    for side, key in (("home", "homeTimeouts"), ("away", "awayTimeouts")):
        if sit.get(key) is not None:
            out[f"{side}_to"] = int(sit[key])
    return out


def fetch(timeout=8):
    r = requests.get(URL, timeout=timeout, headers={"User-Agent": "nfl-market-lab (educational research)"}); r.raise_for_status()
    return r.json()


def games_now(payload=None):
    p = payload if payload is not None else fetch()
    return [(g, ev) for ev in p.get("events", []) if (g := parse_event(ev))]


if __name__ == "__main__":
    if "--probe" in sys.argv:
        for g, _ in games_now():
            print(f"{g['away']}@{g['home']} {g['state']:<4} Q{g['qtr']} {g['secs']}s  {g['away_score']}-{g['home_score']}  "
                  f"off={g['offense']} {g['down']}&{g['ydstogo']} yl100={g['yardline_100']} to={g['home_to']}/{g['away_to']}")
    else:
        print(__doc__)
