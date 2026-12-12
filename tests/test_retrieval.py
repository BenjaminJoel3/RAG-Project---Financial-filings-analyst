from filings_rag.retrieval import RetrievedChunk, keyword_terms, reciprocal_rank_fusion


def chunk(chunk_id: str, score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id,
        "AAPL",
        "Apple Inc.",
        2024,
        "8",
        "Financial Statements",
        "table",
        "u",
        "",
        "t",
        score,
    )


def test_rrf_rewards_chunks_both_methods_rank_highly():
    vector = [chunk("a", 0.9), chunk("b", 0.8), chunk("c", 0.7)]
    keyword = [chunk("c", 12.0), chunk("a", 9.0), chunk("d", 1.0)]
    fused = reciprocal_rank_fusion([vector, keyword], k=3, rrf_k=60)
    assert [c.chunk_id for c in fused] == ["a", "c", "b"]
    assert fused[0].score == 1 / 61 + 1 / 62


def test_rrf_returns_at_most_k():
    assert len(reciprocal_rank_fusion([[chunk("a"), chunk("b")]], k=1)) == 1


def test_keyword_terms_add_finance_synonyms_once():
    terms = keyword_terms("What was Apple's total revenue?")
    assert {"revenue", "sales", "net", "revenues"} <= set(terms)
    assert len(terms) == len(set(terms))
    assert "earnings" in keyword_terms("net income in 2024")
    assert keyword_terms("Supply chain risk") == ["supply", "chain", "risk"]
