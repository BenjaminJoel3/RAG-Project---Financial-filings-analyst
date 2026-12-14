.PHONY: corpus install db-up load golden evidence test eval-retrieval eval ask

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

# Ingest about 100 10-Ks from EDGAR (needs SEC_USER_AGENT) and freeze them as the eval corpus.
corpus:
	mkdir -p data
	python scripts/ingest.py 2>&1 | tee data/ingest.log
	python scripts/freeze_corpus.py --version v2
