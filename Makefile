.PHONY: help data serve lab test guide ledger research
help:
	@echo "make data    pull games + Kalshi prices, rebuild dataset and predictions"
	@echo "make serve   start the website at http://127.0.0.1:8000"
	@echo "make lab     run the hypothesis lab (appends to experiments/LOG.md)"
	@echo "make test    run the tests"
	@echo "make ledger  record forecasts for upcoming games before kickoff"
	@echo "make research  run the hypothesis lab and the Vegas calibration test"
	@echo "make guide   regenerate docs/GUIDE.md from guide.json"

data:
	python -m nfl_market.collect.nfl_pull 2018 2026
	python -m nfl_market.collect.kalshi_pull --series KXNFLGAME
	python -m nfl_market.collect.kalshi_backfill
	python -m nfl_market.build_dataset
	python -m nfl_market.predict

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
