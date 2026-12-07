import numpy as np
import pytest
from nfl_market.parlay_engine import Leg, Pool, Sim, build_parlays, legs_for_game, price_combo, prop_leg


@pytest.fixture(scope="module")
def pool():
    r = np.random.default_rng(0); m = r.normal(0, 13, 4000).round(); t = (r.normal(0, 13, 4000) + 0.0).round()
    return Pool(m, t)


def test_sim_centers_on_the_line(pool):
    s = Sim(3.5, 44.5, pool, n=60000)
    assert s.margin.mean() == pytest.approx(3.5, abs=0.4) and s.total.mean() == pytest.approx(44.5, abs=0.4)
    assert np.allclose(s.home + s.away, s.total) and np.allclose(s.home - s.away, s.margin)


def test_single_leg_probabilities_make_sense(pool):
    s = Sim(3.5, 44.5, pool, n=60000)
    fav = price_combo(s, [Leg("ml", "home", price=.6), Leg("spread", "home", line=-3.5, price=.52)])
    assert 0.4 < fav["joint_p"] < 0.6                           # covering -3.5 is roughly a coin flip
    over, under = [price_combo(s, [Leg("total", side=x, line=44.5)])["joint_p"] for x in ("over", "under")]
    assert over + under == pytest.approx(1.0, abs=0.01)


def test_same_game_legs_are_not_independent(pool):
    s = Sim(6.5, 44.5, pool, n=60000)
    r = price_combo(s, [Leg("spread", "home", line=-6.5), Leg("ml", "home")])
    assert r["lift"] > 1.4                                      # covering implies winning, so the joint beats the product


def test_redundant_and_conflicting_combos_are_dropped(pool):
    s = Sim(6.5, 44.5, pool, n=20000)
    df = build_parlays(s, legs_for_game(6.5, 44.5, -250, 210), top=10000, home="H", away="A")
    legs = df["legs"].tolist()
    assert not any("H ML" in x and "H -6.5" in x for x in legs)            # -6.5 already implies the moneyline
    assert not any("Over 44.5" in x and "Under 44.5" in x for x in legs)   # opposite sides of one market


def test_push_returns_the_stake_not_a_loss(pool):
    s = Sim(3.0, 44.0, pool, n=60000)
    r = price_combo(s, [Leg("spread", "home", line=-3.0, price=.5)])
    assert r["p_no_loss"] > r["joint_p"] + 0.02                 # landing exactly on 3 pushes


def test_prop_correlation_matches_its_setting(pool):
    s = Sim(0.0, 44.5, pool, n=80000)
    leg = prop_leg("qb_pass_yds", "home", 0.5, "QB yds over")
    win = s.outcome(leg)[0].astype(float)
    over_total = s.outcome(Leg("total", side="over", line=44.5))[0].astype(float)
    assert win.mean() == pytest.approx(0.5, abs=0.01)
    assert np.corrcoef(win, over_total)[0, 1] > 0.15             # QB yards and the total move together
    r = price_combo(s, [leg, Leg("total", side="over", line=44.5)])
    assert r["lift"] > 1.15


def test_under_side_flips_the_direction(pool):
    s = Sim(0.0, 44.5, pool, n=60000)
    r = price_combo(s, [prop_leg("qb_pass_yds", "home", 0.5, "QB under", side="under"), Leg("total", side="over", line=44.5)])
    assert r["lift"] < 0.9


def test_prop_marginal_chance_is_respected(pool):
    s = Sim(0.0, 44.5, pool, n=80000)
    for p in (0.2, 0.5, 0.8):
        assert s.outcome(prop_leg("wr_rec_yds", "away", p, f"wr{p}"))[0].mean() == pytest.approx(p, abs=0.01)


def test_api_parlay_build_and_bad_input(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import nfl_market.api as api
    from nfl_market.db import connect
    db = str(tmp_path / "p.db"); c = connect(db)
    r = np.random.default_rng(1)
    for i in range(400):                                          # a small history so the pool exists
        hs, as_ = int(r.integers(6, 35)), int(r.integers(6, 35))
        c.execute("INSERT INTO nfl_games (game_id, season, game_type, gameday, home_team, away_team, home_score, away_score, spread_line, total_line) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (f"h{i}", 2020, "REG", "2020-09-01", "A", "B", hs, as_, 2.5, 44.5))
    c.execute("INSERT INTO nfl_games (game_id, season, game_type, gameday, home_team, away_team, spread_line, total_line, home_moneyline, away_moneyline) VALUES ('up',2026,'REG','2026-12-06','PIT','HOU',2.5,38.5,-145,125)")
    c.commit()
    monkeypatch.setattr(api, "connect", lambda: connect(db)); api._POOL.clear()
    cl = TestClient(api.app)
    ok = cl.get("/parlay/build", params={"game_id": "up", "top": 5}).json()
    assert len(ok["combos"]) == 5 and ok["game"]["home"] == "PIT" and ok["combos"][0]["joint_p"] >= ok["combos"][-1]["joint_p"]
    props = '[{"preset":"qb_pass_yds","team":"away","p":0.5,"label":"Stroud pass yds over 225.5"}]'
    assert any("Stroud" in x["legs"] for x in cl.get("/parlay/build", params={"game_id": "up", "props": props, "top": 200}).json()["combos"])
    assert cl.get("/parlay/build", params={"game_id": "nope"}).status_code == 404
    assert cl.get("/parlay/build", params={"game_id": "up", "props": "[{\"preset\":\"bogus\",\"team\":\"home\",\"p\":.5,\"label\":\"x\"}]"}).status_code == 400
    assert cl.get("/parlay/build", params={"game_id": "up", "max_legs": 9}).status_code == 400
