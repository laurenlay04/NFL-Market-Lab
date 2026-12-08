.PHONY: help start refresh data serve lab test guide ledger research parlay live wp bets
help:
	@echo "make start   start the website (same as double-clicking start.command); data updates by itself"
	@echo "make refresh re-pull everything once by hand (the website does this automatically)"
	@echo "make data    pull games + Kalshi prices, rebuild dataset and predictions"
	@echo "make news    pull today's news links for teams playing this week"
	@echo "make serve   start the website at http://127.0.0.1:8000"
	@echo "make lab     run the hypothesis lab (appends to experiments/LOG.md)"
	@echo "make test    run the tests"
	@echo "make ledger  record forecasts for upcoming games before kickoff"
	@echo "make bets    summarize the real bets in data/bets.csv (ROI, leg hit rates)"
	@echo "make research  run the hypothesis lab and the Vegas calibration test"
	@echo "make guide   regenerate docs/GUIDE.md from guide.json"
	@echo "make parlay  validate the parlay simulator and re-measure prop correlations"
	@echo "make wp      train the in-game win-probability model (run once)"
	@echo "make live    log live games: model vs Kalshi, every 5 seconds, until they finish"

data:
	python -m nfl_market.collect.nfl_pull 2018 2026
	python -m nfl_market.collect.kalshi_pull --series KXNFLGAME
	python -m nfl_market.collect.kalshi_backfill
	python -m nfl_market.build_dataset
	python -m nfl_market.predict
	-python -m nfl_market.collect.news_pull

start:
	./start.command

refresh:
	python -m nfl_market.refresh --force

serve:
	python -m uvicorn nfl_market.api:app --reload

lab:
	python -m nfl_market.research.hypothesis_lab

test:
	python -m pytest -q

guide:
	python -m nfl_market.make_guide

ledger:
	python -m nfl_market.ledger log
	python -m nfl_market.ledger verify

research:
	python -m nfl_market.research.hypothesis_lab
	python -m nfl_market.research.calibration vegas
	python -m nfl_market.research.model_shootout
	python -m nfl_market.research.model_v2
	python -m nfl_market.research.backtest

parlay:
	python -m nfl_market.research.parlay_validation
	python -m nfl_market.research.prop_corr

wp:
	python -m nfl_market.live.wp_model

live:
	python -m nfl_market.live.logger

bets:
	python -m nfl_market.bets
