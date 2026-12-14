from pathlib import Path

from filings_rag.ingest.parse_10k import TABLE_START, html_to_text, parse_10k

HTML = (Path(__file__).parent / "fixtures" / "sample_10k.html").read_text()


def test_hidden_xbrl_header_is_removed():
    assert "HIDDEN-XBRL" not in html_to_text(HTML)


def test_items_are_found_in_order_and_toc_is_skipped():
    sections = parse_10k(HTML)
    assert [s.item for s in sections] == ["1", "1A", "7", "7A", "8", "10"]
    business = next(s for s in sections if s.item == "1")
    assert "designs and sells widgets" in business.text
    assert business.title == "Business"


def test_item_10_is_not_read_as_item_1():
    sections = {s.item: s for s in parse_10k(HTML)}
    assert "proxy statement" in sections["10"].text
    assert "proxy statement" not in sections["1"].text


def test_financial_table_becomes_markdown_with_split_cells_merged():
    mdna = next(s for s in parse_10k(HTML) if s.item == "7")
    assert TABLE_START in mdna.text
    assert "| Net sales | 1,250 | 1,157 |" in mdna.text
    assert "| Cost of sales | (700) | (660) |" in mdna.text


# Patterns seen in real filings: Microsoft repeats a bare "Item 7" page header on every page,
# and Walmart's cross-references ('see "Item 8. Financial Statements..."') start a new line.
REAL_WORLD_HTML = """
<p>Item 7. Management's Discussion and Analysis</p>
<p>Item 7</p><p>Overview of results for the year.</p>
<p>Item 7</p><p>Segment results improved.</p>
<p>As described in "</p><p>Item 8. Financial Statements and Supplementary Data</p>
<p>," revenue is recognised when control transfers.</p>
<p>Item 7</p><p>Liquidity remained strong.</p>
<p>Item 8. Financial Statements and Supplementary Data</p>
<p>Consolidated statements of operations.</p>
"""


def test_running_page_headers_and_cross_references_do_not_split_sections():
    sections = {s.item: s for s in parse_10k(REAL_WORLD_HTML)}
    mdna = sections["7"].text
    assert "Overview of results" in mdna
    assert "revenue is recognised" in mdna
    assert "Liquidity remained strong" in mdna
    assert sections["8"].text.startswith("Financial Statements")
    assert "Consolidated statements of operations" in sections["8"].text


def section(item, text):
    from filings_rag.ingest.parse_10k import ITEM_TITLES, Section

    return Section(item=item, title=ITEM_TITLES[item], text=text)


ANNUAL_REPORT = (
    "Exhibits, Financial Statement Schedules.\n| 3.1 | Certificate |\n"
    "Stock performance graph.\n"
    "Management’s discussion and analysis\n"
    "Net revenue was $177.6 billion.\n"
    "Management’s discussion and analysis\n"
    "Credit costs rose.\n"
    "Report of Independent Registered Public Accounting Firm\n"
    "We have audited the consolidated balance sheets.\n"
    "Consolidated statements of income\n| Total net revenue | 177,556 |\n"
    "Glossary of Terms and Acronyms\nMD&A: Management’s discussion and analysis\n"
    "Signatures\n/s/ Director\n"
)


def test_cross_referenced_mdna_and_statements_are_moved_to_items_7_and_8():
    from filings_rag.ingest.parse_10k import remap_cross_reference

    sections = [
        section("1", "Business text " * 50),
        section("7", "MD&A appears on pages 52–167."),
        section("8", "The Consolidated Financial Statements appear on pages 169–321."),
        section("15", ANNUAL_REPORT),
    ]
    out = {s.item: s.text for s in remap_cross_reference(sections)}
    assert out["7"].startswith("MD&A appears on pages")
    assert "Net revenue was $177.6 billion." in out["7"]
    assert "Credit costs rose." in out["7"] and "audited" not in out["7"]
    assert "| Total net revenue | 177,556 |" in out["8"]
    assert "Glossary" not in out["8"]
    assert "Exhibits" in out["15"] and "Glossary of Terms" in out["15"]
    assert "Net revenue" not in out["15"] and "177,556" not in out["15"]
    assert out["1"] == "Business text " * 50


def test_standard_layout_is_left_alone():
    from filings_rag.ingest.parse_10k import remap_cross_reference

    sections = [
        section("7", "Management's discussion " + "text " * 1000),
        section("8", "Statements " + "rows " * 1000),
        section("15", ANNUAL_REPORT),
    ]
    assert remap_cross_reference(sections) == sections
    # A short Item 7 that is not a page reference is left alone too.
    short = [section("7", "None."), section("8", "x"), section("15", ANNUAL_REPORT)]
    assert remap_cross_reference(short) == short


def test_a_filing_without_item_headings_gives_no_sections():
    from filings_rag.ingest.parse_10k import split_items

    assert split_items("Annual report\nForm 10-K cross-reference index\nPage 12") == []


def test_incorporated_by_reference_pointer_and_long_mdna_heading_are_remapped():
    from filings_rag.ingest.parse_10k import remap_cross_reference

    report = ANNUAL_REPORT.replace(
        "Management’s discussion and analysis\nNet revenue",
        "Management’s Discussion and Analysis of Financial Condition and Results of "
        "Operations\nNet revenue",
        1,
    ).replace("Management’s discussion and analysis\nCredit", "Credit", 1)
    sections = [
        section("7", "The information is incorporated herein by reference."),
        section("8", "Incorporated by reference to the 2024 Annual Report."),
        section("15", report),
    ]
    out = {s.item: s.text for s in remap_cross_reference(sections)}
    assert "Net revenue was $177.6 billion." in out["7"]
    assert "| Total net revenue | 177,556 |" in out["8"]


# Bank of America: a sentence that names an Item and goes on "of this Annual Report".
# Target: "... described in" / "Item 1 on page 2" / "of this Form 10-K" across three lines.
IN_SENTENCE_HTML = """
<p>Item 1. Business</p><p>We sell goods.</p>
<p>Item 1A. Risk Factors</p><p>Risks are many.</p>
<p>Item 7. Management's Discussion and Analysis</p>
<p>Executive overview. In support of the strategy described in</p>
<p>Item 1 on page 2</p><p>of this Form 10-K, we invested.</p>
<p>For more, see Item 1A. Risk Factors of this Annual Report on Form 10-K:</p>
<p>Liquidity remained strong.</p>
<p>Item 8. Financial Statements and Supplementary Data</p><p>Balance sheet.</p>
"""


def test_items_named_inside_a_sentence_do_not_split_sections():
    sections = {s.item: s.text for s in parse_10k(IN_SENTENCE_HTML)}
    assert sections["1"] == "Business\nWe sell goods."
    assert sections["1A"] == "Risk Factors\nRisks are many."
    assert "we invested" in sections["7"]
    assert "Liquidity remained strong." in sections["7"]


def page(body: str, number: int | None) -> str:
    footer = f"<p>{number}</p>" if number is not None else ""
    return f'<div>{body}{footer}</div><div style="page-break-after: always"></div>'


# Citigroup-style filing: no Item headings, a cross-reference index with page ranges (one
# wrapped onto the next row), pages that no row names, and a cover page without a number.
INDEX_HTML = (
    page("<p>FORM 10-K cover</p>", None)
    + page(
        "<p>FORM 10-K CROSS-REFERENCE INDEX</p><table>"
        "<tr><td>Item Number</td><td></td><td>Page</td></tr>"
        "<tr><td>1.</td><td>Business</td><td>3, 7,</td></tr>"
        "<tr><td>9</td><td></td><td></td></tr>"
        "<tr><td>1A.</td><td>Risk Factors</td><td>5</td></tr>"
        "<tr><td>7.</td><td>Management's Discussion and Analysis</td><td>3–4</td></tr>"
        "<tr><td>8.</td><td>Financial Statements and Supplementary Data</td><td>8</td></tr>"
        "</table>",
        2,
    )
    + page("<p>OVERVIEW and MD&amp;A start</p>", 3)
    + page("<p>MD&amp;A results</p>", 4)
    + page("<p>RISK FACTORS</p>", 5)
    + page("<p>CAPITAL RESOURCES</p>", 6)
    + page("<p>Business segments</p>", 7)
    + page("<p>CONSOLIDATED BALANCE SHEET</p>", 8)
    + page("<p>Supervision and regulation</p>", 9)
    + page("<p>SIGNATURES</p>", 10)
)


def test_a_filing_without_item_headings_is_split_by_its_cross_reference_index():
    sections = {s.item: s.text for s in parse_10k(INDEX_HTML)}
    assert sections["7"] == "OVERVIEW and MD&A start\n\nMD&A results"  # 3 also listed for 1
    assert sections["1A"] == "RISK FACTORS\n\nCAPITAL RESOURCES"  # 6 named by no row
    assert sections["1"] == "Business segments\n\nSupervision and regulation"  # wrapped row
    assert sections["8"] == "CONSOLIDATED BALANCE SHEET"
    assert "SIGNATURES" not in "".join(sections.values())
    assert "cover" not in "".join(sections.values())


# Morgan Stanley-style: the index gives only each Item's first page, with the Part in its
# own column, and sub-headings with one page number that must not be read as Items.
START_PAGE_HTML = (
    page(
        "<table><tr><td>Contents</td><td>Part</td><td>Item</td><td>Page</td></tr>"
        "<tr><td>Business</td><td>I</td><td>1</td><td>2</td></tr>"
        "<tr><td>Overview</td><td>2</td><td></td><td></td></tr>"
        "<tr><td>Risk Factors</td><td>1A</td><td>3</td><td></td></tr>"
        "<tr><td>Management's Discussion</td><td>II</td><td>7</td><td>4</td></tr>"
        "<tr><td>Financial Statements</td><td>8</td><td>6</td><td></td></tr>"
        "</table>",
        1,
    )
    + page("<p>Business</p>", 2)
    + page("<p>Risk Factors</p>", 3)
    + page("<p>MD&amp;A</p>", 4)
    + "<div><p>MD&amp;A continued, footer lost</p></div>"
    + '<div style="page-break-before: always"></div>'
    + page("<p>Statements</p><p>6 December 2024 Form 10-K</p>", None)
    + page("<p>Notes</p><p>December 2024 Form 10-K 7</p>", None)
)


def test_an_index_of_start_pages_runs_each_item_to_the_next():
    sections = {s.item: s.text for s in parse_10k(START_PAGE_HTML)}
    assert set(sections) == {"1", "1A", "7", "8"}
    assert sections["7"] == "MD&A\n\nMD&A continued, footer lost"
    assert sections["8"] == "Statements\n\nNotes"


def test_an_index_with_no_page_numbers_gives_no_sections():
    html = page("<table><tr><td>1.</td><td>Business</td><td>None</td></tr></table>", None)
    assert parse_10k(html) == []
