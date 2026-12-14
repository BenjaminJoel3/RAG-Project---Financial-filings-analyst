# Financial filings analyst

A retrieval-augmented generation (RAG) assistant that answers analyst questions about large US
public companies from their SEC 10-K filings, with exact figures, citations to the filing
section, and refusals when the filings don't say.

> "How did Microsoft's cloud revenue growth change between FY2023 and FY2024, and what reasons
> does management give?"

The assistant answers from the filings only: figures come from SEC XBRL data or a deterministic
calculator, and text comes from retrieved filing sections. It declines to give investment
advice. An output guard that rejects any number not grounded in a source is planned for stage 6.

## Why this project

Analysts spend hours paging through 100 to 300 page annual reports to find one figure, compare
it across years or peers, or summarise a risk disclosure. This project shows how to build that
assistant to a professional standard:

- **A testable spec** with measurable success criteria ([docs/spec.md](docs/spec.md)).
- **RAG over long documents with tables**, split by 10-K Item and filtered by company and year.
- **Agentic tool use**: Claude plans multi-step questions and calls search, facts and calculator tools.
- **Evaluation** against a golden dataset, with numeric gold answers from SEC XBRL data and CI gates.
- **Security, governance and cost controls**: injection defences, no-advice guard, audit log,
  per-question cost tracking.

## Status and roadmap

Stages 1 to 5a are merged. Each stage ships as one pull request with
tests, eval results against the committed baseline, and a decision record in
[docs/decisions](docs/decisions).

### Done

| Stage | What was built | Result (dev golden set unless stated) |
| --- | --- | --- |
| 1 | EDGAR ingestion: filing lists, 10-K download, section parsing, chunking, XBRL facts | Apple FY2024 revenue from XBRL matches the 10-K |
| 2 | Baseline RAG and eval harness: Postgres index, vector search, cited answers, golden set v1 | Baseline to beat: 15% of figures exact, 64% false refusals |
| 3 | Retrieval quality: evidence metric, question filters, table captions, hybrid search | 91% of figures exact, 5% false refusals |
| 4 | Agentic tools: XBRL facts, calculator and search; failure breakdown by cause | Every figure exact on 80 numeric questions, 0% false refusals, $0.03 a question |
| 5a | Corpus v2 (95 filings, 19 companies, FY2021 to 2025), golden set v2, sealed test split, error bars | On 79 sealed held-out questions: every figure exact, 0% false refusals, 94% of narrative answers judged correct |

### Roadmap

| Stage | What |
| --- | --- |
| 5b | Retrieval tuning (BM25, chunk size, number of chunks) and an LLM judge calibrated against human labels |
| 6 | Guards, security and governance: grounded numbers, no advice, injection tests |
| 7 | Observability and cost controls: audit log, traces, caching, routing |
| 8 | API, web UI and CI answer-eval gate |
| 9 | Demo video or GIF in this README, plus setup and run instructions |
| 10 | Final evaluation on the sealed test split and a writeup |

## Architecture

```text
SEC EDGAR ──> parse by 10-K Item ──> chunk (tables kept whole) ──> embed ──> Postgres (pgvector + full-text + XBRL facts)

question ──> input guard ──> Claude (plans, calls tools) ──> output guard ──> answer with citations
                                  │
                 search_filings · get_facts · calculate
```

## Getting started

Requires Python 3.11+ and Docker (for Postgres with pgvector).

```bash
python -m venv .venv && source .venv/bin/activate
make install                # package, dev tools and the local embedding model
cp .env.example .env        # set SEC_USER_AGENT and ANTHROPIC_API_KEY
make test                   # unit tests (integration tests run when DATABASE_URL is set)

make db-up                  # Postgres with pgvector on localhost:5432 (or see below)
make load                   # index the frozen eval corpus (95 filings) with embeddings
make eval-retrieval         # recall@5 and MRR on the golden set; free
make eval                   # answers, scores and judge; uses the Anthropic API
```

### Without Docker

Any Postgres 13 or later with the [pgvector](https://github.com/pgvector/pgvector) extension
works; set `DATABASE_URL` in `.env` and skip `make db-up`. Two options that need no Docker:

- **Postgres.app (macOS):** download from [postgresapp.com](https://postgresapp.com/downloads.html)
  (pick the release that supports your macOS version; recent releases include pgvector),
  start the server, then run `createdb filings` and set
  `DATABASE_URL=postgresql://localhost:5432/filings`.
- **Neon (hosted, free tier):** create a project at [neon.tech](https://neon.tech), copy its
  connection string and set `DATABASE_URL=postgresql://...neon.tech/neondb?sslmode=require`.

`make load` enables the extension itself and gives a clear error if the server lacks it.
Integration tests run against the same server when `DATABASE_URL` is exported in your shell;
they create and drop a temporary database, so they need a role that can create databases.

To ingest other companies or years:

```bash
python scripts/ingest.py --tickers AAPL MSFT --years 2023 2024    # writes data/
python scripts/load_index.py --corpus data
```

Ask a question from the command line (needs an Anthropic API key in `.env`):

```bash
make ask Q="What was Apple's total revenue for fiscal year 2024?"
```

Or from Python:

```python
from filings_rag.answer import Answerer
from filings_rag.config import Settings, make_anthropic_client
from filings_rag.db import connect
from filings_rag.embeddings import make_embedder
from filings_rag.query import filters_for
from filings_rag.retrieval import Retriever

settings = Settings()
retriever = Retriever(connect(settings.database_url), make_embedder(settings.embedding_model))
question = "What was Apple's total revenue for fiscal year 2024?"
chunks = retriever.search(question, filters=filters_for(question))
answer = Answerer(make_anthropic_client(settings)).answer(question, chunks)
print(answer.render())
```

### How a question is answered

Claude Opus 5.5 works through three tools (`agent.py`), at most 8 calls per question:

| Tool | What it does |
| --- | --- |
| `get_facts` | Exact reported figures from the 10-K's XBRL data, by company, metric and fiscal year (`tools/facts.py`). A metric map turns "net sales" or "diluted EPS" into each company's XBRL concepts (`tools/metrics.py`). |
| `calculate` | Changes, percentage changes, ratios and margins, computed in code (`tools/calculator.py`). |
| `search_filings` | Hybrid search over the filing text and tables, filtered by company and year (`retrieval.py`). Each chunk carries its filing, section and table caption (`context.py`). |

Facts and passages come back as citable search results, so every figure in the answer cites
the filing it came from. When the tools find nothing, the answer says the filings do not
contain the information. The stage 3 single-retrieval answerer (`answer.py`) is still
available with `--pipeline rag`.

## Evaluation

See [evals/README.md](evals/README.md). The eval corpus is 95 frozen 10-K filings from 19
large US companies, fiscal years 2021 to 2025. The golden set has 68 original dev items
(figure lookups and year-on-year changes with gold values from SEC XBRL data, narrative
questions, and questions the assistant must refuse), 34 stage 4 items (more year-on-year
changes, margins and cross-company comparisons) and golden set v2: 156 reviewed items across eight
categories, about 30% of them in a sealed test split that is run once per stage. Every
report gives 95% confidence intervals and sorts wrong answers by cause. CI runs unit and
integration tests and a retrieval eval that fails the build if scores drop by more than 2
points against the recorded baseline.

### Data source and fair access

All data comes from [SEC EDGAR](https://www.sec.gov/edgar), which is free to use. The client
follows the SEC [fair access policy](https://www.sec.gov/os/accessing-edgar-data): it sends a
declared User-Agent with a contact email, stays below 10 requests per second, and caches every
response so each file is downloaded once.

## Repository layout

```text
docs/              spec, decisions, model card and data sheet (later stages)
src/filings_rag/
  ingest/          EDGAR client, 10-K parser, chunker
  db.py            Postgres schema and loaders (pgvector, full-text, XBRL facts)
  query.py         company and fiscal year filters read from the question
  context.py       chunk headers and table captions added at index time
  retrieval.py     vector, full-text and hybrid search with filters
  agent.py         tool-using answerer (stage 4 default)
  tools/           get_facts, metric map, calculator
  answer.py        cited answers from one retrieval (stage 3)
  evaluation/      scorers and the LLM judge
scripts/           ingest, load_index, build_golden(_extra), build_evidence, run_eval, ask
evals/             frozen corpus, golden dataset, baseline reports
tests/             unit and integration tests
```

## Disclaimer

Answers are based on SEC filings and are not investment advice.
