"""JSON API for the iOS app (read-only; paper trading only, not betting advice).

Run:  uvicorn nfl_market.api:app --reload        then open http://127.0.0.1:8000/docs
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from nfl_market.build_dataset import parse, mid
from nfl_market.db import connect
from nfl_market.paths import GUIDE_JSON, STATIC
from nfl_market.markets import latest_market_probs
from nfl_market.slip import price_parlay, price_single

app = FastAPI(title="NFL Market Lab API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])

EDGE_THRESHOLD = 0.05      # paper-trade only when model and market differ by >= 5 points
DISCLAIMER = "Research tool. Paper trading only. Not betting advice."


def game_dict(r, market):
    model = r["model_home_prob"]
    edge = None if market is None or model is None else model - market
    return {
        "game_id": r["game_id"], "season": r["season"], "week": r["week"],
        "date": r["gameday"], "kickoff_et": r["gametime"],
        "home_team": r["home_team"], "away_team": r["away_team"],
        "home_score": r["home_score"], "away_score": r["away_score"],
        "completed": r["home_score"] is not None,
        "model_home_prob": model, "market_home_prob": market, "edge": edge,
        "flagged": edge is not None and abs(edge) >= EDGE_THRESHOLD,
        "spread_line": r["spread_line"], "total_line": r["total_line"],     # spread > 0 means home favored
        "home_qb_out": bool(r["home_qb_out"]), "away_qb_out": bool(r["away_qb_out"]),
    }


def team_facts(conn, season):
    """{team: short facts} from team_stats; empty until stats_pull.py has run."""
    out = {}
    for t, w, l, ti, ppg, papg, o, d in conn.execute(
            "SELECT team, wins, losses, ties, ppg, papg, off_epa_rank, def_epa_rank FROM team_stats WHERE season=?",
            (season,)):
        out[t] = {"record": f"{w}-{l}" + (f"-{ti}" if ti else ""), "ppg": ppg, "papg": papg,
                  "off_rank": o, "def_rank": d}
    return out


def query_games(conn, where="", params=()):
    conn.row_factory = __import__("sqlite3").Row
    return conn.execute(f"""
        SELECT g.*, p.model_home_prob FROM nfl_games g
        LEFT JOIN predictions p ON p.game_id = g.game_id
        {where} ORDER BY g.gameday, g.gametime""", params).fetchall()


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "disclaimer": DISCLAIMER}


@app.get("/games")
def games(status: str = Query("upcoming", pattern="^(upcoming|completed)$"),
          week: int | None = None, limit: int = 50):
    conn = connect()
    season = conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    cond = "WHERE g.season=? AND g.home_score IS " + ("NULL" if status == "upcoming" else "NOT NULL")
    params = [season]
    if week is not None:
        cond += " AND g.week=?"; params.append(week)
    rows = query_games(conn, cond, params)
    if status == "completed":
        rows = rows[::-1]
    market = latest_market_probs(conn)
    hist = {r[0]: r[1] for r in conn.execute("SELECT game_id, market_home_prob FROM market_vs_outcome")} \
        if conn.execute("SELECT name FROM sqlite_master WHERE name='market_vs_outcome'").fetchone() else {}
    facts = team_facts(conn, season)
    out = []
    for r in rows[:limit]:
        m = market.get((r["gameday"], r["away_team"], r["home_team"])) if status == "upcoming" \
            else hist.get(r["game_id"])
        d = game_dict(r, m)
        d["facts"] = {"home": facts.get(r["home_team"]), "away": facts.get(r["away_team"])}
        out.append(d)
    return {"disclaimer": DISCLAIMER, "games": out}


@app.get("/picks")
def picks(limit: int = 5):
    """Upcoming games ranked by how far the model's view is from Kalshi's price.
    Paper picks only. Backtests show the model trails the market, so a big gap is
    usually the model missing information (injuries, weather), not an edge."""
    conn = connect()
    season = conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    rows = query_games(conn, "WHERE g.season=? AND g.home_score IS NULL", (season,))
    reasons = dict(conn.execute("SELECT game_id, reason FROM predictions").fetchall())
    market = latest_market_probs(conn)
    out = []
    for r in rows:
        k = market.get((r["gameday"], r["away_team"], r["home_team"]))
        m = r["model_home_prob"]
        if k is None or m is None:
            continue
        buy_home = m > k
        model_p, price = (m, k) if buy_home else (1 - m, 1 - k)
        gap = model_p - price
        if gap < EDGE_THRESHOLD:
            continue
        out.append({
            "game_id": r["game_id"], "date": r["gameday"], "kickoff_et": r["gametime"],
            "away_team": r["away_team"], "home_team": r["home_team"],
            "pick": r["home_team"] if buy_home else r["away_team"],
            "pick_side": "home" if buy_home else "away",
            "model_prob": round(model_p, 3), "market_price": round(price, 3),
            "gap_pts": round(gap * 100, 1),
            "reason": reasons.get(r["game_id"]),
        })
    out.sort(key=lambda x: -x["gap_pts"])
    return {"disclaimer": DISCLAIMER, "edge_threshold": EDGE_THRESHOLD, "picks": out[:limit],
            "caveat": "In backtests this model scored worse than the market, so treat these as hypotheses to test, not recommendations."}


@app.get("/games/{game_id}")
def game(game_id: str):
    conn = connect()
    rows = query_games(conn, "WHERE g.game_id=?", (game_id,))
    if not rows:
        raise HTTPException(404, "game not found")
    r = rows[0]
    market = latest_market_probs(conn).get((r["gameday"], r["away_team"], r["home_team"]))
    d = game_dict(r, market)
    d["spread_line"], d["total_line"] = r["spread_line"], r["total_line"]
    return d


def taker_fee(p):
    """Kalshi standard taker fee per contract: 0.07 * P * (1 - P). Real fees round up to a
    cent per order, so this slightly understates cost on small orders."""
    return 0.07 * p * (1 - p)


@app.get("/record")
def record():
    """Paper-trade log. On finished games with both a model view and a Kalshi pre-kickoff
    price, 'buy' the side the model likes when it differs from the market midpoint by
    >= EDGE_THRESHOLD. Filled at the ASK, minus the taker fee. A contract bought at price p
    pays $1 if it wins."""
    conn = connect()
    has = conn.execute("SELECT name FROM sqlite_master WHERE name='market_vs_outcome'").fetchone()
    cols = [r[1] for r in conn.execute("PRAGMA table_info(market_vs_outcome)")] if has else []
    ask_cols = "home_ask" in cols
    trades, net_cum, gross_cum = [], 0.0, 0.0
    if has:
        rows = conn.execute(f"""
            SELECT m.game_id, m.gameday, m.home_team, m.away_team, m.market_home_prob, m.home_win,
                   p.model_home_prob, {"m.home_ask, m.away_ask" if ask_cols else "NULL, NULL"}
            FROM market_vs_outcome m JOIN predictions p ON p.game_id = m.game_id
            WHERE m.home_win IS NOT NULL ORDER BY m.gameday""").fetchall()
        for gid, day, home, away, mk, win, md, h_ask, a_ask in rows:
            gap = abs(md - mk)
            if gap < EDGE_THRESHOLD:
                continue
            buy_home = md > mk
            mid = mk if buy_home else 1 - mk
            price = (h_ask if buy_home else a_ask) or mid       # fill at ask when we have it
            fee = taker_fee(price)
            won = bool(win) == buy_home
            gross = (1 - mid) if won else -mid
            net = ((1 - price) if won else -price) - fee
            gross_cum += gross; net_cum += net
            trades.append({"game_id": gid, "date": day, "pick": home if buy_home else away,
                           "price": round(price, 3), "fee": round(fee, 3),
                           "gap_pts": round(gap * 100, 1),
                           "model_prob": round(md if buy_home else 1 - md, 3),
                           "won": won, "pnl_units": round(net, 3), "gross_units": round(gross, 3),
                           "cumulative": round(net_cum, 3)})
    n = len(trades)
    wins = sum(t["won"] for t in trades)
    pnl = [t["pnl_units"] for t in trades]
    mean = sum(pnl) / n if n else 0.0
    sd = (sum((x - mean) ** 2 for x in pnl) / (n - 1)) ** 0.5 if n > 1 else 0.0
    swing = sd * n ** 0.5                                  # one standard deviation of the total
    buckets = []
    for lo, hi, label in ((5, 10, "5 to 10 pts"), (10, 15, "10 to 15 pts"), (15, 1000, "15+ pts")):
        b = [t for t in trades if lo <= t["gap_pts"] < hi]
        bw = sum(t["won"] for t in b)
        buckets.append({"label": label, "n": len(b), "wins": bw,
                        "win_rate": round(bw / len(b), 3) if b else None,
                        "avg_price": round(sum(t["price"] for t in b) / len(b), 3) if b else None,
                        "units": round(sum(t["pnl_units"] for t in b), 3)})
    return {"disclaimer": DISCLAIMER, "edge_threshold": EDGE_THRESHOLD, "trades": trades,
            "by_gap": buckets,
            "summary": {"n_trades": n, "wins": wins,
                        "win_rate": round(wins / n, 3) if n else None,
                        "avg_price": round(sum(t["price"] for t in trades) / n, 3) if n else None,
                        "units": round(net_cum, 3),                 # net of ask and fees
                        "units_gross_mid": round(gross_cum, 3),     # at midpoint, no fees
                        "fees": round(sum(t["fee"] for t in trades), 3),
                        "typical_swing": round(swing, 2),
                        "ask_prices_used": ask_cols,
                        "note": "Small samples are noise. If the profit is smaller than the typical swing, it is indistinguishable from luck."}}


# ---------------------------------------------------------------- stats endpoints
STAT_LABELS = {
    "qb_pass_yds": "QB passing yards", "rb_rush_yds": "RB rushing yards", "rb_rec": "RB receptions",
    "wr_rec_yds": "WR receiving yards", "wr_rec": "WR receptions",
    "te_rec_yds": "TE receiving yards", "te_rec": "TE receptions",
}


def current_season(conn):
    return conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]


def next_opponents(conn, season):
    """{team: (opponent, home/away, date, kickoff)} for the next unplayed week."""
    wk = conn.execute("SELECT MIN(week) FROM nfl_games WHERE season=? AND home_score IS NULL", (season,)).fetchone()[0]
    out = {}
    for h, a, d, k in conn.execute("""SELECT home_team, away_team, gameday, gametime FROM nfl_games
                                      WHERE season=? AND week=? AND home_score IS NULL""", (season, wk)):
        out[h] = (a, "home", d, k); out[a] = (h, "away", d, k)
    return out, wk


@app.get("/stats/teams")
def stats_teams():
    conn = connect(); season = current_season(conn)
    rows = conn.execute("""SELECT team, games, wins, losses, ties, ppg, papg, off_epa_play, def_epa_play,
                                  pass_ypg, rush_ypg, pass_allowed_ypg, rush_allowed_ypg, off_epa_rank, def_epa_rank
                           FROM team_stats WHERE season=? ORDER BY (off_epa_rank + def_epa_rank)""", (season,)).fetchall()
    keys = ["team", "games", "wins", "losses", "ties", "ppg", "papg", "off_epa_play", "def_epa_play",
            "pass_ypg", "rush_ypg", "pass_allowed_ypg", "rush_allowed_ypg", "off_epa_rank", "def_epa_rank"]
    return {"season": season, "teams": [dict(zip(keys, r)) for r in rows],
            "note": "EPA = expected points added per play. Offense: higher is better. Defense: lower is better. Rank 1 = best."}


@app.get("/stats/defense")
def stats_defense(stat: str = "wr_rec_yds"):
    if stat not in STAT_LABELS:
        raise HTTPException(400, f"stat must be one of {list(STAT_LABELS)}")
    conn = connect(); season = current_season(conn)
    nxt, wk = next_opponents(conn, season)
    rows = conn.execute("""SELECT team, per_game, rank, games FROM def_vs_pos
                           WHERE season=? AND stat_key=? ORDER BY rank DESC""", (season, stat)).fetchall()
    out = []
    for team, pg, rk, g in rows:
        opp = nxt.get(team)
        out.append({"team": team, "allowed_per_game": round(pg, 1), "rank": rk, "games": g,
                    "next_opponent": opp[0] if opp else None})
    return {"season": season, "stat": stat, "label": STAT_LABELS[stat], "week": wk,
            "note": "Rank 32 = allows the most (softest defense). Ranks are public and move a lot week to week.",
            "defenses": out}


MIN_PLAYER = {"qb_pass_yds": 150, "rb_rush_yds": 35, "rb_rec": 2.5, "wr_rec_yds": 40, "wr_rec": 3.5,
              "te_rec_yds": 25, "te_rec": 2.5}      # ignore low-volume players


@app.get("/mismatches")
def mismatches(limit: int = 15, min_rank: int = 24):
    """Watchlist: next week's matchups where a soft defense faces a productive player.
    Pure descriptive stats: no lines, no odds, no claim of an edge."""
    conn = connect(); season = current_season(conn)
    nxt, wk = next_opponents(conn, season)
    out = []
    for defense, (offense, side, day, ko) in nxt.items():
        for key, label in STAT_LABELS.items():
            r = conn.execute("SELECT rank, per_game FROM def_vs_pos WHERE season=? AND team=? AND stat_key=?",
                             (season, defense, key)).fetchone()
            if not r or r[0] < min_rank:
                continue
            p = conn.execute("""SELECT player, per_game, games FROM player_form
                                WHERE season=? AND team=? AND stat_key=? ORDER BY per_game DESC LIMIT 1""",
                             (season, offense, key)).fetchone()
            if not p or p[1] < MIN_PLAYER[key]:
                continue
            league = conn.execute("""SELECT AVG(per_game) FROM def_vs_pos WHERE season=? AND stat_key=?""",
                                  (season, key)).fetchone()[0]
            out.append({"defense": defense, "offense": offense, "date": day, "kickoff_et": ko,
                        "stat": label, "defense_rank": r[0], "allowed_per_game": round(r[1], 1),
                        "league_avg_allowed": round(league, 1),
                        "player": p[0], "player_per_game": round(p[1], 1), "player_games": p[2],
                        "softness_pct": round((r[1] / league - 1) * 100, 1),
                        "naive_projection": round(p[1] * r[1] / league, 1)})
    out.sort(key=lambda x: -x["softness_pct"])
    return {"season": season, "week": wk, "mismatches": out[:limit],
            "caveat": "Descriptive only. naive_projection = player season average x (what the defense allows / league average). Sportsbooks already price these matchups, and ranks are noisy. Test before trusting."}


@app.get("/report")
def report():
    conn = connect()
    row = conn.execute("SELECT json FROM report_card WHERE key='walk_forward'").fetchone()
    if not row:
        raise HTTPException(404, "Run stats_pull.py first")
    import json
    return json.loads(row[0])


# ---------------------------------------------------------------- paper bet slip
@app.get("/slip/markets")
def slip_markets():
    """Live Kalshi game-winner markets, both sides of each game, with the price you would pay
    (the ask) and the model's chance. Nothing is ever placed: this feeds the Paper slip tab."""
    conn = connect()
    rows = conn.execute("""
        SELECT s.ticker, s.yes_bid, s.yes_ask, s.last_price, s.volume, s.pulled_at
        FROM kalshi_snapshots s
        JOIN (SELECT ticker, MAX(pulled_at) m FROM kalshi_snapshots GROUP BY ticker) x
          ON s.ticker = x.ticker AND s.pulled_at = x.m
        WHERE s.status IN ('active','open')""").fetchall()
    season = conn.execute("SELECT MAX(season) FROM nfl_games").fetchone()[0]
    sched = {(r[0], r[1], r[2]): r for r in conn.execute("""
        SELECT g.gameday, g.away_team, g.home_team, g.game_id, g.gametime, p.model_home_prob
        FROM nfl_games g LEFT JOIN predictions p ON p.game_id = g.game_id
        WHERE g.season=? AND g.home_score IS NULL""", (season,))}
    games = {}
    for ticker, bid, ask, last, vol, pulled in rows:
        parsed = parse(ticker)
        if not parsed:
            continue
        date, away, home, side = parsed
        s = sched.get((date, away, home))
        if s is None:                    # not an unplayed game on this season's schedule
            continue
        g = games.setdefault((date, away, home), {
            "game_id": s[3], "date": date, "kickoff_et": s[4], "away_team": away, "home_team": home,
            "model_home_prob": s[5], "pulled_at": pulled, "sides": {}})
        m = mid(bid, ask, last)
        price = ask if ask is not None else last
        mp = None if s[5] is None else (s[5] if side == home else 1 - s[5])
        g["sides"][side] = {"team": side, "ticker": ticker,
                            "bid": bid, "ask": ask, "last": last, "mid": m, "price": price,
                            "price_is_ask": ask is not None, "volume": vol,
                            "model_prob": None if mp is None else round(mp, 4)}
    out = [g for g in games.values() if g["sides"]]
    out.sort(key=lambda g: (g["date"], g["kickoff_et"] or ""))
    return {"disclaimer": DISCLAIMER, "games": out,
            "note": "Price is the ask, what you would pay to buy one side right now. Both asks add to more than 100% because the market keeps a small gap between them."}


@app.get("/slip/calc")
def slip_calc(price: float = Query(..., gt=0, lt=1), stake: float = Query(10, ge=0, le=100000),
              prob: float | None = Query(None, gt=0, lt=1)):
    """What one paper bet would cost, pay and need. See slip.py."""
    return {"disclaimer": DISCLAIMER, **price_single(price, stake, prob)}


@app.get("/slip/parlay")
def slip_parlay(prices: str, stake: float = Query(10, ge=0, le=100000),
                probs: str | None = None, rho: float | None = Query(None, ge=-1, le=1)):
    """A stack of legs that must all win. prices='0.57,0.15' (comma separated, 1 to 8 legs)."""
    try:
        p = [float(x) for x in prices.split(",") if x.strip()]
        q = [float(x) for x in probs.split(",") if x.strip()] if probs else None
    except ValueError:
        raise HTTPException(400, "prices and probs must be comma-separated numbers between 0 and 1")
    if not 1 <= len(p) <= 8 or any(not 0 < x < 1 for x in p):
        raise HTTPException(400, "give 1 to 8 prices strictly between 0 and 1")
    if q is not None and (len(q) != len(p) or any(not 0 < x < 1 for x in q)):
        raise HTTPException(400, "probs must match prices one for one, each between 0 and 1")
    return {"disclaimer": DISCLAIMER, **price_parlay(p, stake, q, rho)}


# ---------------------------------------------------------------- guide + status
@app.get("/ledger")
def ledger_view():
    """The live, hash-chained forecast record: Brier vs market, cumulative gap, paper trades."""
    from nfl_market.ledger import summary
    return {"disclaimer": DISCLAIMER, **summary(connect())}


@app.get("/guide")
def guide():
    import json
    return json.loads((GUIDE_JSON).read_text())


@app.get("/status")
def status():
    """When was each dataset last refreshed? The page shows this so stale data is obvious."""
    conn = connect()
    one = lambda q: conn.execute(q).fetchone()[0]
    return {"prices_updated": one("SELECT MAX(pulled_at) FROM kalshi_snapshots"),
            "predictions_updated": one("SELECT MAX(updated_at) FROM predictions"),
            "season": one("SELECT MAX(season) FROM nfl_games"),
            "completed_games": one("SELECT COUNT(*) FROM nfl_games WHERE home_score IS NOT NULL AND season=(SELECT MAX(season) FROM nfl_games)"),
            "paper_trades_ready": bool(conn.execute("SELECT name FROM sqlite_master WHERE name='market_vs_outcome'").fetchone()),
            "stats_ready": bool(conn.execute("SELECT 1 FROM report_card LIMIT 1").fetchone())}
