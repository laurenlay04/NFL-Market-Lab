"""Join Kalshi pre-kickoff prices to NFL games and outcomes.

For each game we take the LAST hourly candle that ended at or before kickoff
(never later: prices after kickoff reflect the game being played = leakage).

Kalshi ticker format: KXNFLGAME-26NOV01KCDEN-DEN
  date=26NOV01, away=KC, home=DEN, last part = team this market pays out for.
Kalshi uses JAC/LAR where the schedule uses JAX/LA.

Output table `market_vs_outcome` (one row per game) + a printed summary
showing how well the MARKET itself predicts winners (your model's target to beat).
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from nfl_market.db import connect

KALSHI_TO_SCHED = {"JAC": "JAX", "LAR": "LA"}
MONTHS = {m: i for i, m in enumerate(
    "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
TICKER_RE = re.compile(r"^KXNFLGAME-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)-([A-Z]+)$")
TEAMS = ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU",
         "IND","JAX","KC","LA","LAC","LV","MIA","MIN","NE","NO","NYG","NYJ","PHI","PIT",
         "SEA","SF","TB","TEN","WAS"]
KALSHI_CODES = sorted(set(TEAMS) | {"JAC", "LAR"}, key=len, reverse=True)


def split_teams(blob):
    """'KCDEN' -> ('KC','DEN'); tries every split so 2/3-letter codes both work."""
    for i in range(2, len(blob) - 1):
        a, h = blob[:i], blob[i:]
        if a in KALSHI_CODES and h in KALSHI_CODES:
            return a, h
    return None


def parse(ticker):
    m = TICKER_RE.match(ticker)
    if not m:
        return None
    yy, mon, dd, blob, side = m.groups()
    teams = split_teams(blob)
    if not teams or mon not in MONTHS:
        return None
    date = f"20{yy}-{MONTHS[mon]:02d}-{int(dd):02d}"
    away, home = (KALSHI_TO_SCHED.get(t, t) for t in teams)
    return date, away, home, KALSHI_TO_SCHED.get(side, side)


def kickoff_ts(gameday, gametime):
    dt = datetime.fromisoformat(f"{gameday} {gametime}").replace(tzinfo=ZoneInfo("America/New_York"))
    return int(dt.timestamp())


def mid(bid, ask, price):
    if bid is not None and ask is not None:
        return (bid + ask) / 2
    return price


def main():
    conn = connect()
    conn.execute("DROP TABLE IF EXISTS market_vs_outcome")
    conn.execute("""CREATE TABLE market_vs_outcome (
        game_id TEXT PRIMARY KEY, season INT, week INT, gameday TEXT,
        home_team TEXT, away_team TEXT, kickoff_ts INT,
        market_home_prob REAL, hours_before_kickoff REAL,
        vegas_home_prob REAL, home_win INT,
        home_ask REAL, away_ask REAL)""")
    tickers = [r[0] for r in conn.execute("SELECT DISTINCT ticker FROM kalshi_candles")]
    prices = {}   # (game_key, team) -> (prob, candle_ts)
    skipped = 0
    for t in tickers:
        p = parse(t)
        if not p:
            skipped += 1
            continue
        date, away, home, side = p
        g = conn.execute("""SELECT game_id, gametime FROM nfl_games
                            WHERE gameday=? AND home_team=? AND away_team=?""",
                         (date, home, away)).fetchone()
        if not g or not g[1]:
            skipped += 1
            continue
        ko = kickoff_ts(date, g[1])
        c = conn.execute("""SELECT end_period_ts, yes_bid_close, yes_ask_close, price_close
                            FROM kalshi_candles WHERE ticker=? AND end_period_ts<=?
                            ORDER BY end_period_ts DESC LIMIT 1""", (t, ko)).fetchone()
        if not c:
            continue
        prob = mid(c[1], c[2], c[3])
        if prob is not None:
            ask = c[2] if c[2] is not None else prob
            prices[(g[0], side)] = (prob, c[0], ko, ask)
    n = 0
    for game_id in {k[0] for k in prices}:
        row = conn.execute("""SELECT season, week, gameday, home_team, away_team,
                                     home_score, away_score, home_moneyline, away_moneyline
                              FROM nfl_games WHERE game_id=?""", (game_id,)).fetchone()
        season, week, day, home, away, hs, as_, hml, aml = row
        ph, pa = prices.get((game_id, home)), prices.get((game_id, away))
        if not ph or not pa:
            continue                       # need both sides to remove the spread/vig
        prob = ph[0] / (ph[0] + pa[0])
        vegas = None
        if hml and aml:
            dec = lambda ml: 100 / (-ml) + 1 if ml < 0 else ml / 100 + 1
            ih, ia = 1 / dec(hml), 1 / dec(aml)
            vegas = ih / (ih + ia)
        win = None if hs is None or as_ is None or hs == as_ else int(hs > as_)
        conn.execute("INSERT INTO market_vs_outcome VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (game_id, season, week, day, home, away, ph[2], prob,
                      (ph[2] - ph[1]) / 3600, vegas, win, ph[3], pa[3]))
        n += 1
    conn.commit()
    print(f"{n} games joined ({skipped} tickers skipped)")
    rows = conn.execute("SELECT market_home_prob, vegas_home_prob, home_win FROM market_vs_outcome WHERE home_win IS NOT NULL").fetchall()
    if rows:
        k = len(rows)
        acc = sum((p > .5) == bool(w) for p, _, w in rows) / k
        brier = sum((p - w) ** 2 for p, _, w in rows) / k
        print(f"Kalshi market: accuracy {acc:.1%}, Brier {brier:.4f}  (coin flip = 0.2500)")
        v = [(q, w) for _, q, w in rows if q is not None]
        if v:
            vb = sum((q - w) ** 2 for q, w in v) / len(v)
            print(f"Vegas moneyline: Brier {vb:.4f} on {len(v)} games")


if __name__ == "__main__":
    main()
