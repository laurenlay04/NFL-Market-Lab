"""Paper bet-slip math. No betting happens here: this only answers "what would this pay, and
how often would it have to win to be worth it?" using Kalshi's own price and fee rules.

A Kalshi contract costs `price` dollars (e.g. 0.57) and pays $1.00 if it wins, $0 if not.
The price is therefore also the market's chance of winning. Buying costs a taker fee of
0.07 * contracts * price * (1 - price), rounded UP to the next cent per order.

Run `python -m nfl_market.slip` for a few worked examples.
"""
import math

FEE_RATE = 0.07


def clamp_price(p):
    return min(0.99, max(0.01, float(p)))


def order_fee(contracts, price):
    """Taker fee for one order, rounded up to the next cent (Kalshi's published formula)."""
    raw = FEE_RATE * contracts * price * (1 - price)
    return math.ceil(round(raw * 100, 6)) / 100


def american(p):
    """The same probability written as sportsbook odds, for people used to +150 / -200."""
    p = min(0.99, max(0.01, p))
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def price_single(price, stake, prob=None):
    """One contract-type bet. `prob` is YOUR chance (optional); default is to trust the market."""
    price = clamp_price(price)
    stake = max(0.0, float(stake))
    unit = price + FEE_RATE * price * (1 - price)           # approx all-in cost of one contract
    n = int(stake // unit)
    # fee rounding can push the total a few cents over the stake: back off one contract if so
    while n > 0 and n * price + order_fee(n, price) > stake + 1e-9:
        n -= 1
    out = {"price": round(price, 4), "implied_chance": round(price, 4),
           "implied_odds": american(price), "stake": round(stake, 2), "contracts": n}
    if n == 0:
        out["note"] = "Stake is too small to buy one contract at this price."
        return out
    fee = order_fee(n, price)
    total = round(n * price + fee, 2)
    breakeven = total / n                                   # win rate where EV = 0, fee included
    out.update({
        "cost_before_fee": round(n * price, 2), "fee": fee, "total_cost": total,
        "payout_if_win": float(n), "profit_if_win": round(n - total, 2),
        "loss_if_lose": total,
        "breakeven_chance": round(breakeven, 4),
        "cost_of_fee_pts": round((breakeven - price) * 100, 2),
    })
    q = price if prob is None else float(prob)
    ev = q * n - total
    out["your_chance"] = round(q, 4)
    out["expected_profit"] = round(ev, 2)
    out["expected_return_pct"] = round(ev / total * 100, 1)
    return out


def price_parlay(prices, stake, probs=None, rho=None):
    """A 'stack': your winnings roll into the next leg, so every leg must win.

    prices: what you pay per leg (the ask). probs: your chance per leg (default: the price,
    i.e. trust the market). rho: optional correlation between two legs (only used for 2 legs).
    Fees are modeled per contract without cent rounding, so tiny stakes will differ slightly
    from a real order.
    """
    prices = [clamp_price(p) for p in prices]
    k = len(prices)
    if k == 0:
        return {"legs": 0}
    stake = max(0.0, float(stake))
    probs = [clamp_price(q) for q in (probs if probs else prices)]
    unit = [p + FEE_RATE * p * (1 - p) for p in prices]
    ladder, cum_p, cum_m = [], 1.0, 1.0
    for i in range(k):
        cum_p *= probs[i]
        cum_m /= unit[i]
        ladder.append({"legs": i + 1, "chance_all_win": round(cum_p, 4),
                       "payout_multiple": round(cum_m, 2)})
    p_all = cum_p
    note = "Legs treated as independent."
    if k == 2 and rho is not None and abs(rho) > 1e-12:
        a, b = probs
        joint = a * b + rho * math.sqrt(a * (1 - a) * b * (1 - b))
        p_all = min(min(a, b), max(max(0.0, a + b - 1), joint))   # stay inside possible bounds
        note = (f"Two legs with correlation {rho:+.2f}: the chance both hit is {p_all:.1%} instead of {a * b:.1%}. "
                "A real sportsbook or Kalshi combo already prices that relationship in and adds margin, so a "
                "positive result here is not a real edge unless you have measured the correlation better than they have.")
    elif k > 2 and rho:
        note = "A single correlation number only works for 2 legs, so these legs are treated as independent."
    mult = cum_m
    payout = stake * mult
    ev = p_all * payout - stake
    return {
        "legs": k, "stake": round(stake, 2),
        "chance_all_win": round(p_all, 4), "chance_lose": round(1 - p_all, 4),
        "fair_multiple": round(1 / p_all, 2) if p_all > 0 else None,   # what it WOULD pay at zero margin
        "payout_multiple": round(mult, 2),
        "payout_if_win": round(payout, 2), "profit_if_win": round(payout - stake, 2),
        "expected_profit": round(ev, 2), "expected_return_pct": round(ev / stake * 100, 1) if stake else None,
        "ladder": ladder, "note": note,
    }


if __name__ == "__main__":
    s = price_single(0.57, 10)
    print("Single, 57c, $10:", s)
    p = price_parlay([0.57, 0.15], 10)
    print("Parlay 57c + 15c, $10:", p)
