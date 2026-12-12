.PHONY: install db-up load golden evidence test eval-retrieval eval ask

install:
	pip install -e ".[dev]"

db-up:
	docker compose up -d db

load:
	python scripts/load_index.py

golden:
	python scripts/build_golden.py
	python scripts/build_golden_extra.py

evidence:
	python scripts/build_evidence.py

test:
	pytest

eval-retrieval:
	python scripts/run_eval.py --mode retrieval

eval:
	python scripts/run_eval.py --mode full --judge

# make ask Q="What was Apple's total revenue for fiscal year 2024?"
ask:
	python scripts/ask.py --show-chunks "$(Q)"
