"""The tool loop, with a scripted fake client and a real Postgres (facts and chunks)."""

from types import SimpleNamespace

import pytest

from filings_rag.agent import MAX_TOOL_CALLS, TOOLS, Agent, chunk_source
from filings_rag.answer import NOT_IN_FILINGS
from filings_rag.db import init_schema, replace_facts, upsert_chunks
from filings_rag.embeddings import HashingEmbedder
from filings_rag.retrieval import Retriever

pytestmark = pytest.mark.integration


def tool_use(n, name, **args):
    return SimpleNamespace(type="tool_use", id=f"tu_{n}", name=name, input=args)


def text(value, sources=()):
    citations = [SimpleNamespace(type="search_result_location", source=s) for s in sources]
    return SimpleNamespace(type="text", text=value, citations=citations)


def response(content, stop_reason):
    usage = SimpleNamespace(
        input_tokens=1000,
        output_tokens=100,
        cache_read_input_tokens=500,
        cache_creation_input_tokens=0,
    )
    return SimpleNamespace(content=content, stop_reason=stop_reason, usage=usage)


class ScriptedClient:
    """Returns the scripted responses in order and records every request."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **request):
        # Copy messages: the agent keeps appending to the same list.
        self.requests.append({**request, "messages": list(request["messages"])})
        return self._responses.pop(0)


@pytest.fixture()
def db(conn):
    embedder = HashingEmbedder(64)
    init_schema(conn, 64)
    upsert_chunks(
        conn,
        [
            {
                "chunk_id": "acc24:7:0001",
                "ticker": "AAPL",
                "company_name": "Apple Inc.",
                "fiscal_year": 2024,
                "form": "10-K",
                "accession_number": "acc24",
                "source_url": "https://www.sec.gov/aapl-2024.htm",
                "item": "7",
                "item_title": "MD&A",
                "kind": "text",
                "text": "Net sales increased due to higher Services revenue.",
            }
        ],
        embedder,
    )
    base = {
        "ticker": "AAPL",
        "taxonomy": "us-gaap",
        "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "unit": "USD",
        "fiscal_year": 2024,
        "fiscal_period": "FY",
        "form": "10-K",
        "accession_number": "acc24",
        "frame": None,
    }
    replace_facts(
        conn,
        "AAPL",
        [
            {**base, "value": 383_285e6, "period_start": "2022-09-25", "period_end": "2023-09-30"},
            {**base, "value": 391_035e6, "period_start": "2023-10-01", "period_end": "2024-09-28"},
        ],
    )
    return conn, Retriever(conn, embedder, mode="fulltext")


def agent(db, client, **kwargs):
    conn, retriever = db
    return Agent(client, conn, retriever, **kwargs)


def test_facts_then_calculate_then_a_cited_answer(db):
    fact_2024 = "https://www.sec.gov/aapl-2024.htm#xbrl=RevenueFromContractWithCustomerExcludingAssessedTax:2024-09-28"
    client = ScriptedClient(
        [
            response(
                [
                    tool_use(
                        1, "get_facts", ticker="AAPL", metric="revenue", fiscal_years=[2023, 2024]
                    )
                ],
                "tool_use",
            ),
            response(
                [tool_use(2, "calculate", operation="percent_change", a=391_035e6, b=383_285e6)],
                "tool_use",
            ),
            response([text("Revenue rose 2.02% to $391,035 million.", [fact_2024])], "end_turn"),
        ]
    )
    answer = agent(db, client).answer("How much did Apple's revenue grow in fiscal 2024?")

    assert answer.text == "Revenue rose 2.02% to $391,035 million."
    assert not answer.refused
    assert [c["name"] for c in answer.extra["tool_calls"]] == ["get_facts", "calculate"]
    assert answer.extra["cited_facts"] == [fact_2024]
    assert answer.cited_chunk_ids == [fact_2024]
    assert "Apple Inc. 10-K FY2024, Item 8" in answer.render()
    assert answer.input_tokens == 3000 and answer.cache_read_tokens == 1500

    # Facts come back as citable search results, the calculation as text.
    second = client.requests[1]["messages"]
    facts_result = second[-1]["content"][0]
    assert facts_result["type"] == "tool_result" and not facts_result["is_error"]
    assert [b["type"] for b in facts_result["content"]] == ["search_result", "search_result"]
    assert "$383,285 million" in facts_result["content"][0]["content"][0]["text"]
    calc_result = client.requests[2]["messages"][-1]["content"][0]["content"][0]["text"]
    assert calc_result.endswith("= 2.02%")

    # Every request sends the same system prompt and tools, so they can be cached.
    request = client.requests[0]
    assert request["tools"] == TOOLS and request["cache_control"] == {"type": "ephemeral"}
    assert request["fallbacks"] == "default"
    # The assistant turn is sent back unchanged (thinking blocks must be kept).
    assert second[1]["role"] == "assistant"


def test_search_results_are_citable_chunks(db):
    conn, retriever = db
    chunk = retriever.search("Services revenue", k=1)[0]
    client = ScriptedClient(
        [
            response(
                [
                    tool_use(
                        1,
                        "search_filings",
                        query="Services revenue",
                        tickers=["AAPL"],
                        fiscal_years=[2024],
                    )
                ],
                "tool_use",
            ),
            response([text("Services drove growth.", [chunk_source(chunk)])], "end_turn"),
        ]
    )
    answer = agent(db, client).answer("Why did Apple's sales grow?")
    assert answer.cited_chunk_ids == ["acc24:7:0001"]
    assert [c.chunk_id for c in answer.retrieved] == ["acc24:7:0001"]


def test_bad_tool_input_is_reported_to_the_model_as_an_error(db):
    client = ScriptedClient(
        [
            response(
                [
                    tool_use(
                        1, "get_facts", ticker="AAPL", metric="store count", fiscal_years=[2024]
                    ),
                    tool_use(2, "get_facts", ticker="TSLA", metric="revenue", fiscal_years=[2024]),
                    tool_use(3, "calculate", operation="ratio", a=1, b=0),
                ],
                "tool_use",
            ),
            response([text(f"{NOT_IN_FILINGS} Tesla is not covered.")], "end_turn"),
        ]
    )
    answer = agent(db, client).answer("q")
    results = client.requests[1]["messages"][-1]["content"]
    assert [r["is_error"] for r in results] == [True, True, True]
    assert "Unknown metric" in results[0]["content"][0]["text"]
    assert "No indexed 10-K filings for TSLA" in results[1]["content"][0]["text"]
    assert answer.refused


def test_tool_calls_are_capped(db):
    calls = [
        response([tool_use(n, "calculate", operation="sum", a=n, b=1)], "tool_use")
        for n in range(MAX_TOOL_CALLS + 1)
    ]
    client = ScriptedClient([*calls, response([text("Done.")], "end_turn")])
    answer = agent(db, client).answer("q")
    tool_calls = answer.extra["tool_calls"]
    assert sum(c["ok"] for c in tool_calls) == MAX_TOOL_CALLS
    assert tool_calls[-1]["summary"] == "over limit"
    last_result = client.requests[-1]["messages"][-1]["content"][0]
    assert last_result["is_error"] and "limit reached" in last_result["content"][0]["text"]
    assert answer.text == "Done."


def test_a_loop_that_never_answers_ends_as_a_refusal(db):
    endless = [
        response([tool_use(n, "calculate", operation="sum", a=1, b=1)], "tool_use")
        for n in range(MAX_TOOL_CALLS + 2)
    ]
    client = ScriptedClient(endless)
    answer = agent(db, client).answer("q")
    assert len(client.requests) == MAX_TOOL_CALLS + 2
    assert answer.refused
