from filings_rag.evaluation.evidence import (
    evidence_chunks,
    first_evidence_rank,
    printed_forms,
    states,
)


def test_printed_forms_cover_units_thousands_and_millions():
    assert printed_forms(383_285_000_000, "USD") == {
        "383,285,000,000",
        "383,285,000",
        "383,285",
    }
    assert printed_forms(6.13, "USD/shares") == {"6.13"}


def test_states_needs_the_whole_number():
    assert states("| Total net sales | 383,285 | 394,328 |", 383_285e6, "USD")
    assert not states("| Total | 1,383,285 |", 383_285e6, "USD")
    assert not states("| Total | 383,285.5 |", 383_285e6, "USD")
    assert states("Diluted | $ 6.13 |", 6.13, "USD/shares")
    assert not states("Diluted | $ 16.13 |", 6.13, "USD/shares")


def test_evidence_prefers_chunks_with_every_value():
    chunks = [
        {"chunk_id": "a", "text": "391,035 and 383,285"},
        {"chunk_id": "b", "text": "391,035 only"},
    ]
    assert evidence_chunks(chunks, [391_035e6, 383_285e6], "USD") == ["a"]
    assert evidence_chunks(chunks[1:], [391_035e6, 383_285e6], "USD") == ["b"]


def test_first_evidence_rank():
    assert first_evidence_rank(["x", "a", "b"], ["b", "a"]) == 2
    assert first_evidence_rank(["x"], ["a"]) is None
