from nfl_market.bets import load, summary


def write(tmp_path):
    b = tmp_path / "bets.csv"
    l = tmp_path / "legs.csv"
    b.write_text("bet_id,platform,platform_ref,kind,sport,game_id,game_date,matchup,stake,max_payout,payout,result,notes\n"
                 "1,Kalshi,X,combo,NFL,g,2026-12-07,A vs B,2.00,31.79,0.00,lost,\n"
                 "2,Kalshi,Y,single,NFL,g,2026-12-07,A vs B,5.00,9.00,9.00,won,\n"
                 "3,Kalshi,Z,single,NFL,g,2026-12-14,A vs B,1.00,2.00,0,pending,\n")
    l.write_text("bet_id,leg,player,team,stat,line,side,result\n"
                 "1,1,P,DAL,receptions,5,yes,miss\n1,2,Q,SEA,receptions,2,yes,hit\n1,3,R,DAL,rushing_yards,60,no,hit\n")
    return b, l


def test_summary_totals_and_legs(tmp_path):
    s = summary(*write(tmp_path))
    assert s["settled"]["bets"] == 2 and s["pending"] == 1
    assert s["settled"]["profit"] == 2.0 and s["settled"]["roi_pct"] == 28.6
    assert s["by_kind"]["combo"]["profit"] == -2.0
    rec = next(x for x in s["legs_by_stat"] if x["stat"] == "receptions")
    assert rec == {"stat": "receptions", "legs": 2, "hit": 1, "hit_rate": 0.5}
    combo = s["bets"][0]
    assert len(combo["legs"]) == 3 and combo["implied_chance"] == round(2 / 31.79, 4)


def test_real_file_loads():
    bets, legs = load()
    assert set(legs.bet_id) <= set(bets.bet_id)


def test_bad_result_rejected(tmp_path):
    b, l = write(tmp_path)
    b.write_text(b.read_text().replace("pending", "maybe"))
    try:
        summary(b, l)
        assert False
    except ValueError:
        pass
