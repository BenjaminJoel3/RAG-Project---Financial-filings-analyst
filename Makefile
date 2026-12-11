.PHONY: install db-up load golden test eval-retrieval eval baseline

install:
	pip install -e ".[dev,embeddings]"

db-up:
	docker compose up -d db

load:
	python scripts/load_index.py

golden:
	python scripts/build_golden.py

test:
	pytest

eval-retrieval:
	python scripts/run_eval.py --mode retrieval

eval:
	python scripts/run_eval.py --mode full --judge
