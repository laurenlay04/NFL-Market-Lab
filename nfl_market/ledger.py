"""Live ledger: an append-only, hash-chained record of forecasts made BEFORE kickoff.

Why it exists: a backtest can be re-run until it looks good. A ledger cannot. Each entry stores the
model's probability, the Kalshi price at that moment, and a SHA-256 hash that includes the previous
entry's hash, so editing or deleting any past row breaks every later hash (`verify` shows it).
Committing `data/ledger.csv` to git on a schedule adds an outside timestamp.

    python -m nfl_market.ledger log      # record every upcoming game (refuses games already kicked off)
    python -m nfl_market.ledger verify   # check the chain
    python -m nfl_market.ledger export   # write data/ledger.csv
    python -m nfl_market.ledger restore  # reload an empty database from data/ledger.csv (scheduled job)
"""
import hashlib
import sys
from datetime import datetime, timezone

import pandas as pd

from nfl_market.build_dataset import kickoff_ts
from nfl_market.db import connect
from nfl_market.markets import latest_sides
from nfl_market.paths import DATA

EDGE_THRESHOLD = 0.05
FEE_RATE = 0.07
FIELDS = ["logged_at", "game_id", "season", "week", "gameday", "away_team", "home_team", "kickoff_utc",
          "model_home_prob", "market_home_prob", "pick_side", "pick_price", "pick_model_prob", "flagged"]
GENESIS = "0" * 64


def chain_hash(prev, row):
    text = prev + "|" + "|".join("" if v is None else str(v) for v in row)
    return hashlib.sha256(text.encode()).hexdigest()


def kickoff_utc(gameday, gametime):
    return datetime.fromtimestamp(kickoff_ts(gameday, gametime or "13:00"), timezone.utc).isoformat(timespec="seconds")


def decide(model_p, sides, home, away):
    """Market probability and the paper pick (same rule as the Biggest gaps tab). Price paid = the ask."""
    if home not in sides or away not in sides:
        return None, None, None, None, 0
    mh, ma = sides[home]["mid"], sides[away]["mid"]
    k = mh / (mh + ma)
    buy_home = model_p > k
    model_side = model_p if buy_home else 1 - model_p
    mkt_side = k if buy_home else 1 - k
    team = home if buy_home else away
    ask = sides[team]["ask"]
    price = ask if ask is not None else sides[team]["mid"]
    flagged = int(model_side - mkt_side >= EDGE_THRESHOLD)
    return round(k, 4), ("home" if buy_home else "away"), round(price, 4), round(model_side, 4), flagged


def log_upcoming(conn, now=None):
    """Append one entry per unplayed game whose kickoff is still in the future and whose numbers changed."""
    now = now or datetime.now(timezone.utc)
    season = conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    games = conn.execute("""SELECT g.game_id, g.season, g.week, g.gameday, g.away_team, g.home_team, g.gametime, p.model_home_prob
        FROM nfl_games g JOIN predictions p ON p.game_id = g.game_id
        WHERE g.season=? AND g.home_score IS NULL""", (season,)).fetchall()
    sides = latest_sides(conn)
    last = conn.execute("SELECT hash FROM ledger ORDER BY id DESC LIMIT 1").fetchone()
    prev = last[0] if last else GENESIS
    added = late = same = 0
    for gid, se, wk, day, away, home, gt, mp in games:
        ko = kickoff_utc(day, gt)
        if datetime.fromisoformat(ko) <= now:
            late += 1
            continue
        k, side, price, side_p, flagged = decide(mp, sides.get((day, away, home), {}), home, away)
        prior = conn.execute("SELECT model_home_prob, market_home_prob FROM ledger WHERE game_id=? ORDER BY id DESC LIMIT 1", (gid,)).fetchone()
        if prior and abs(prior[0] - mp) < 1e-4 and (prior[1] == k or (prior[1] is not None and k is not None and abs(prior[1] - k) < 5e-4)):
            same += 1
            continue
        row = (now.isoformat(timespec="seconds"), gid, se, wk, day, away, home, ko, round(float(mp), 4), k, side, price, side_p, flagged)
        h = chain_hash(prev, row)
        conn.execute(f"INSERT INTO ledger ({','.join(FIELDS)}, prev_hash, hash) VALUES ({','.join('?' * (len(FIELDS) + 2))})", row + (prev, h))
        prev = h
        added += 1
    conn.commit()
    return {"added": added, "unchanged": same, "already_started": late}


def verify(conn):
    """Recompute every hash. Returns (ok, entries, first_bad_id)."""
    prev, n = GENESIS, 0
    for r in conn.execute(f"SELECT id, {','.join(FIELDS)}, prev_hash, hash FROM ledger ORDER BY id"):
        rid, row, ph, h = r[0], tuple(r[1:1 + len(FIELDS)]), r[-2], r[-1]
        if ph != prev or chain_hash(prev, row) != h:
            return False, n, rid
        prev, n = h, n + 1
    return True, n, None


def official(conn):
    """The forecast that counts for each game: the LAST entry logged before kickoff, joined to the result."""
    df = pd.read_sql_query(f"""SELECT l.*, g.home_score, g.away_score FROM ledger l
        JOIN nfl_games g ON g.game_id = l.game_id WHERE l.logged_at < l.kickoff_utc""", conn)
    if df.empty:
        return df
    df = df.sort_values("id").groupby("game_id", as_index=False).last()
    df["graded"] = df.home_score.notna() & (df.home_score != df.away_score)
    df["home_win"] = (df.home_score > df.away_score).astype(float).where(df.graded)
    return df.sort_values("kickoff_utc").reset_index(drop=True)


def paper_pnl(price, p_model_side, won):
    fee = FEE_RATE * price * (1 - price)
    return (1 - price - fee) if won else -(price + fee)


def summary(conn):
    ok, n, bad = verify(conn)
    df = official(conn)
    out = {"chain_ok": ok, "entries": n, "first_bad_id": bad, "forecast_games": int(len(df)),
           "pending": int((~df.graded).sum()) if len(df) else 0, "graded": 0, "series": [], "trades": [],
           "last_logged": conn.execute("SELECT MAX(logged_at) FROM ledger").fetchone()[0]}
    if df.empty:
        return out
    g = df[df.graded].copy()
    out["graded"] = int(len(g))
    if g.empty:
        return out
    g["mb"] = (g.model_home_prob - g.home_win) ** 2
    has_mkt = g.market_home_prob.notna()
    g["kb"] = ((g.market_home_prob - g.home_win) ** 2).where(has_mkt)
    both = g[has_mkt]
    out["model_brier"] = round(float(g.mb.mean()), 4)
    out["market_brier"] = round(float(both.kb.mean()), 4) if len(both) else None
    out["model_brier_same_games"] = round(float(both.mb.mean()), 4) if len(both) else None
    out["coin_brier"] = 0.25
    cum = 0.0
    for r in g.itertuples():
        d = None if pd.isna(r.kb) else float(r.mb - r.kb)
        cum += d or 0.0
        out["series"].append({"date": r.gameday, "game": f"{r.away_team}@{r.home_team}", "model_p": r.model_home_prob,
                              "market_p": None if pd.isna(r.market_home_prob) else r.market_home_prob,
                              "home_win": int(r.home_win), "diff": d, "cum_diff": round(cum, 4)})
    cu = 0.0
    for r in g[g.flagged == 1].itertuples():
        won = (r.home_win == 1) == (r.pick_side == "home")
        pnl = paper_pnl(r.pick_price, r.pick_model_prob, won)
        cu += pnl
        out["trades"].append({"date": r.gameday, "pick": r.home_team if r.pick_side == "home" else r.away_team,
                              "price": r.pick_price, "won": bool(won), "pnl_units": round(pnl, 3), "cumulative": round(cu, 3)})
    return out


def restore(conn, path=None):
    """Rebuild an EMPTY ledger table from data/ledger.csv (used by the scheduled job, which starts with a fresh database).
    Refuses if the file's hashes do not match its rows, so a hand-edited CSV is rejected."""
    path = path or DATA / "ledger.csv"
    if conn.execute("SELECT COUNT(*) FROM ledger").fetchone()[0] or not path.exists():
        return 0
    df = pd.read_csv(path).astype(object).where(lambda d: d.notna(), None)
    prev = GENESIS
    rows = []
    for r in df.to_dict("records"):
        row = tuple(r[f] for f in FIELDS)
        h = chain_hash(prev, tuple(None if v is None else (int(v) if f in ("season", "week", "flagged") else v) for f, v in zip(FIELDS, row)))
        if h != r["hash"]:
            raise ValueError(f"ledger.csv does not match its own hashes near {r['game_id']}")
        rows.append(tuple(None if v is None else (int(v) if f in ("season", "week", "flagged") else v) for f, v in zip(FIELDS, row)) + (prev, h))
        prev = h
    conn.executemany(f"INSERT INTO ledger ({','.join(FIELDS)}, prev_hash, hash) VALUES ({','.join('?' * (len(FIELDS) + 2))})", rows)
    conn.commit()
    return len(rows)


def export(conn):
    DATA.mkdir(exist_ok=True)
    pd.read_sql_query(f"SELECT {','.join(FIELDS)}, hash FROM ledger ORDER BY id", conn).to_csv(DATA / "ledger.csv", index=False)


def main(cmd):
    conn = connect()
    if cmd == "log":
        print(log_upcoming(conn))
    elif cmd == "verify":
        ok, n, bad = verify(conn)
        print(f"chain OK, {n} entries" if ok else f"CHAIN BROKEN at entry id {bad} (after {n} good entries)")
    elif cmd == "restore":
        print(f"restored {restore(conn)} entries")
    elif cmd == "export":
        export(conn)
        print("wrote data/ledger.csv")
    else:
        sys.exit("usage: python -m nfl_market.ledger log|verify|export|restore")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "log")
