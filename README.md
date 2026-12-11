# Financial filings analyst

A retrieval-augmented generation (RAG) assistant that answers analyst questions about large US
public companies from their SEC 10-K filings, with exact figures, citations to the filing
section, and refusals when the filings don't say.

> "How did Microsoft's cloud revenue growth change between FY2023 and FY2024, and what reasons
> does management give?"

The assistant answers from the filings only: figures come from SEC XBRL data or a deterministic
calculator, text comes from retrieved filing sections, and an output guard rejects any number
that is not grounded in a source. It never gives investment advice.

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

## Status

| Stage | What | Status |
| --- | --- | --- |
| 1 | EDGAR ingestion: filing lists, 10-K download, section parsing, chunking, XBRL facts | Done |
| 2 | Baseline RAG and eval harness: Postgres index, vector search, cited answers, golden set v1 | In review |
| 3 | Better retrieval: hybrid search, reranker | Planned |
| 4 | Agentic tools and numeric grounding guard | Planned |
| 5 | Security, governance and cost controls | Planned |
| 6 | API, UI, CI eval gates, deployed demo | Planned |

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
make load                   # index the frozen eval corpus (12 filings) with embeddings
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

1. `query.py` reads the companies and fiscal years the question names and turns them into
   filters.
2. `retrieval.py` searches those filings two ways, by meaning (pgvector) and by keywords
   with finance synonyms (Postgres full-text search), and fuses the two rankings.
3. Each chunk carries a header with its filing, section and, for tables, the caption above
   the table (statement name and unit), added at index time by `context.py`.
4. `answer.py` sends the chunks to Claude as citable search results; the answer cites the
   chunks it used, or says the filings do not contain the information.

## Evaluation

See [evals/README.md](evals/README.md). The golden set has 68 dev items: figure lookups and
year-on-year changes with gold values from SEC XBRL data, narrative questions, and questions
the assistant must refuse. CI runs unit and integration tests and a retrieval eval that
fails the build if scores drop by more than 2 points against the recorded baseline.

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
  answer.py        cited answers from retrieved chunks
  evaluation/      scorers and the LLM judge
scripts/           ingest, load_index, build_golden, build_evidence, run_eval, ask
evals/             frozen corpus, golden dataset, baseline reports
tests/             unit and integration tests
```

## Disclaimer

Answers are based on SEC filings and are not investment advice.
