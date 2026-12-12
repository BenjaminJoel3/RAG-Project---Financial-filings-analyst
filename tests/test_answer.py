from types import SimpleNamespace

import pytest

from filings_rag.answer import DISCLAIMER, NOT_IN_FILINGS, SYSTEM_PROMPT, Answerer
from filings_rag.retrieval import RetrievedChunk


def chunk(n: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"acc-{n}:8:0000",
        ticker="AAPL",
        company_name="Apple Inc.",
        fiscal_year=2024,
        item="8",
        item_title="Financial Statements and Supplementary Data",
        kind="table",
        source_url=f"https://www.sec.gov/doc{n}.htm",
        context=f"Apple Inc. (AAPL) 10-K, fiscal year 2024, Item 8. Table: caption {n}",
        text=f"chunk text {n}",
        score=0.9,
    )


def text_block(text, indexes=()):
    citations = [
        SimpleNamespace(type="search_result_location", search_result_index=i) for i in indexes
    ]
    return SimpleNamespace(type="text", text=text, citations=citations)


class FakeClient:
    def __init__(self, content, stop_reason="end_turn"):
        self.requests = []
        response = SimpleNamespace(
            content=content,
            stop_reason=stop_reason,
            usage=SimpleNamespace(
                input_tokens=5000,
                output_tokens=200,
                cache_read_input_tokens=0,
                cache_creation_input_tokens=0,
            ),
        )
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))
        self._response = response

    def _create(self, **request):
        self.requests.append(request)
        return self._response


def test_request_sends_chunks_as_citable_search_results_then_the_question():
    client = FakeClient([text_block("ok")])
    Answerer(client).answer("What was revenue?", [chunk(1), chunk(2)])
    request = client.requests[0]
    content = request["messages"][0]["content"]
    assert [b["type"] for b in content] == ["search_result", "search_result", "text"]
    assert content[0]["citations"] == {"enabled": True}
    assert content[0]["source"] == "https://www.sec.gov/doc1.htm"
    assert content[-1]["text"] == "What was revenue?"
    assert request["system"] == SYSTEM_PROMPT
    assert request["model"] == "claude-opus-5-5"
    assert request["fallbacks"] == "default"


def test_citations_map_back_to_chunk_ids_in_order_without_duplicates():
    content = [
        text_block("Net sales were $391,035 million", [1]),
        text_block(" and net income $93,736 million.", [1, 0]),
    ]
    answer = Answerer(FakeClient(content)).answer("q", [chunk(1), chunk(2)])
    assert answer.text == "Net sales were $391,035 million and net income $93,736 million."
    assert answer.cited_chunk_ids == ["acc-2:8:0000", "acc-1:8:0000"]
    assert not answer.refused


def test_fixed_sentence_marks_a_refusal():
    content = [text_block(f"{NOT_IN_FILINGS} The 10-Ks do not cover 2015.")]
    assert Answerer(FakeClient(content)).answer("q", [chunk(1)]).refused


def test_api_refusal_stop_reason_counts_as_refusal():
    answer = Answerer(FakeClient([], stop_reason="refusal")).answer("q", [chunk(1)])
    assert answer.refused
    assert answer.text == NOT_IN_FILINGS


def test_cost_uses_list_prices():
    answer = Answerer(FakeClient([text_block("ok")])).answer("q", [chunk(1)])
    # 5,000 input tokens at $4/M + 200 output tokens at $20/M
    assert answer.cost_usd == pytest.approx(0.024)


def test_render_lists_cited_sources_and_disclaimer():
    answer = Answerer(FakeClient([text_block("Revenue rose.", [0])])).answer("q", [chunk(1)])
    rendered = answer.render()
    assert "[1] Apple Inc. 10-K FY2024, Item 8" in rendered
    assert rendered.endswith(DISCLAIMER)


def test_chunk_context_travels_with_the_text_so_the_model_sees_the_unit():
    client = FakeClient([text_block("ok")])
    Answerer(client).answer("q", [chunk(1)])
    sent = client.requests[0]["messages"][0]["content"][0]["content"][0]["text"]
    assert (
        sent == "Apple Inc. (AAPL) 10-K, fiscal year 2024, Item 8. Table: caption 1\n\nchunk text 1"
    )


def test_prompt_allows_calculations_from_cited_figures():
    assert "percentage change" in SYSTEM_PROMPT
    assert "(In millions)" in SYSTEM_PROMPT
