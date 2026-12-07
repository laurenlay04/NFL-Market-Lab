from nfl_market.build_dataset import parse, split_teams


def test_standard_ticker():
    assert parse("KXNFLGAME-26DEC06HOUPIT-HOU") == ("2026-12-06", "HOU", "PIT", "HOU")


def test_kalshi_codes_map_to_schedule_codes():
    assert parse("KXNFLGAME-26DEC06JACLAR-JAC") == ("2026-12-06", "JAX", "LA", "JAX")


def test_two_and_three_letter_codes_split_correctly():
    assert split_teams("KCDEN") == ("KC", "DEN")
    assert split_teams("GBLAC") == ("GB", "LAC")
    assert split_teams("LVNYJ") == ("LV", "NYJ")


def test_garbage_returns_none():
    assert parse("KXNFLGAME-26XXX06HOUPIT-HOU") is None
    assert parse("SOMETHINGELSE") is None
