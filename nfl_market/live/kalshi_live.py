"""The Kalshi home-side price for one game, polled cheaply (one small request per tick after the first lookup)."""
from nfl_market.build_dataset import parse
from nfl_market.collect.kalshi_pull import get, pick, to_prob

SERIES = "KXNFLGAME"


def find_home_ticker(home, away, date):
    """The market whose YES side is the HOME team winning this game, or None."""
    cursor = None
    while True:
        params = {"series_ticker": SERIES, "limit": 200, **({"cursor": cursor} if cursor else {})}
        data = get("/markets", **params)
        for m in data.get("markets", []):
            p = parse(m.get("ticker", ""))
            if p and p[0] == date and p[1] == away and p[2] == home and p[3] == home:
                return m["ticker"]
        cursor = data.get("cursor")
        if not cursor:
            return None


def quote(ticker):
    """(bid, ask, mid) as 0-1 probabilities for the home side, or (None, None, None)."""
    m = get(f"/markets/{ticker}").get("market", {})
    bid, ask = to_prob(pick(m, "yes_bid", "yes_bid_dollars")), to_prob(pick(m, "yes_ask", "yes_ask_dollars"))
    if bid is not None and ask is not None and ask > 0:
        return bid, ask, (bid + ask) / 2
    last = to_prob(pick(m, "last_price", "last_price_dollars"))
    return bid, ask, last
