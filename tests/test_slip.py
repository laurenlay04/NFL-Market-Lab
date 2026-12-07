import math
import pytest
from nfl_market.slip import order_fee, american, price_single, price_parlay


def test_fee_rounds_up_to_next_cent():
    # 17 contracts at 57c: 0.07*17*0.57*0.43 = 0.2917 -> 0.30
    assert order_fee(17, 0.57) == 0.30
    assert order_fee(1, 0.50) == 0.02          # 0.0175 -> 0.02


def test_fee_is_zero_at_extremes_and_symmetric():
    assert order_fee(100, 0.01) == order_fee(100, 0.99)
    assert order_fee(0, 0.5) == 0


def test_american_odds_round_trip_signs():
    assert american(0.5) == -100
    assert american(0.25) == 300
    assert american(0.75) == -300


def test_single_hand_check():
    r = price_single(0.57, 10)
    assert r["contracts"] == 17 and r["fee"] == 0.30
    assert r["total_cost"] == 9.99 and r["profit_if_win"] == 7.01
    assert r["breakeven_chance"] == pytest.approx(0.5876, abs=1e-3)


def test_single_never_spends_more_than_stake():
    for price in (0.03, 0.18, 0.5, 0.57, 0.91, 0.97):
        for stake in (1, 2.5, 10, 37, 100):
            assert price_single(price, stake)["total_cost"] <= stake + 1e-9


def test_trusting_the_market_loses_the_fee():
    r = price_single(0.50, 100)           # your chance = price -> expected result is about minus the fee
    assert r["expected_profit"] < 0


def test_parlay_multiplies_and_longer_pays_more():
    two = price_parlay([0.6, 0.5], 10)
    three = price_parlay([0.6, 0.5, 0.4], 10)
    assert three["payout_multiple"] > two["payout_multiple"] > 1
    assert two["chance_all_win"] == pytest.approx(0.30, abs=1e-6)


def test_parlay_correlation_is_clipped_to_possible_range():
    r = price_parlay([0.9, 0.2], 10, rho=1.0)
    assert r["chance_all_win"] <= 0.2 + 1e-9          # cannot exceed the smaller leg
    r = price_parlay([0.9, 0.2], 10, rho=-1.0)
    assert r["chance_all_win"] >= 0.1 - 1e-9          # Frechet lower bound = 0.9 + 0.2 - 1


def test_bad_prices_are_clamped_not_crashing():
    assert price_single(0, 10)["contracts"] >= 0
    assert price_single(1.5, 10)["contracts"] >= 0
