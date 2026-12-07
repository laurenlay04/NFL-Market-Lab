"""Latest saved Kalshi prices, shared by the website API and the live ledger."""
from nfl_market.build_dataset import mid, parse


def latest_sides(conn):
    """Newest snapshot per live market -> {(date, away, home): {team: {bid, ask, last, mid}}}."""
    rows = conn.execute("""
        SELECT s.ticker, s.yes_bid, s.yes_ask, s.last_price FROM kalshi_snapshots s
        JOIN (SELECT ticker, MAX(pulled_at) m FROM kalshi_snapshots GROUP BY ticker) x
          ON s.ticker = x.ticker AND s.pulled_at = x.m
        WHERE s.status IN ('active','open')""").fetchall()
    out = {}
    for ticker, bid, ask, last in rows:
        p = parse(ticker)
        if p and (m := mid(bid, ask, last)) is not None:
            date, away, home, side = p
            out.setdefault((date, away, home), {})[side] = {"bid": bid, "ask": ask, "last": last, "mid": m}
    return out


def latest_market_probs(conn):
    """{(date, away, home): home win probability}, from the two sides' midpoints."""
    out = {}
    for key, d in latest_sides(conn).items():
        _, away, home = key
        if home in d and away in d:
            out[key] = d[home]["mid"] / (d[home]["mid"] + d[away]["mid"])
    return out
