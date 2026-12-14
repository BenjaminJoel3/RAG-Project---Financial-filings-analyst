from filings_rag.context import add_context, caption_from


def chunk(n, kind, text, item="8", accession="acc-1"):
    return {
        "chunk_id": f"{accession}:{item}:{n:04d}",
        "ticker": "AAPL",
        "company_name": "Apple Inc.",
        "fiscal_year": 2023,
        "accession_number": accession,
        "item": item,
        "item_title": "Financial Statements and Supplementary Data",
        "kind": kind,
        "text": text,
    }


INTRO = (
    "The financial statements are included below.\n"
    "Apple Inc. | 2023 Form 10-K | 27\n"
    "Apple Inc.\n"
    "CONSOLIDATED STATEMENTS OF OPERATIONS\n"
    "(In millions, except per-share amounts)"
)


def test_caption_is_the_heading_above_the_table_without_page_furniture():
    assert caption_from(INTRO, "Apple Inc.") == (
        "CONSOLIDATED STATEMENTS OF OPERATIONS (In millions, except per-share amounts)"
    )
    assert caption_from("Some text.\n42\n", "Apple Inc.") == "Some text."


def test_every_chunk_gets_a_header_and_tables_get_their_caption():
    out = add_context(
        [
            chunk(0, "text", INTRO),
            chunk(1, "table", "| Total net sales | 383,285 |"),
            chunk(2, "table", "| Net income | 96,995 |"),
            chunk(3, "table", "| Other | 1 |", item="7"),
        ]
    )
    assert out[0]["context"] == (
        "Apple Inc. (AAPL) 10-K, fiscal year 2023, "
        "Item 8: Financial Statements and Supplementary Data."
    )
    assert out[1]["context"].endswith(
        "Table: CONSOLIDATED STATEMENTS OF OPERATIONS (In millions, except per-share amounts)"
    )
    # A table straight after a table keeps the caption; one in a new section gets none.
    assert out[2]["context"] == out[1]["context"]
    assert "Table:" not in out[3]["context"]
    # Inputs are not changed.
    assert out[1]["text"] == "| Total net sales | 383,285 |"


def test_bank_style_page_footers_are_furniture():
    text = "Consolidated statements of income\nJPMorgan Chase & Co./2024 Form 10-K 172"
    assert caption_from(text, "JPMorgan Chase & Co.") == "Consolidated statements of income"
