"""Turn a 10-K HTML document into sections (one per Item) with tables kept as Markdown.

10-K filings follow a fixed outline (Item 1 Business, Item 1A Risk Factors, Item 7 MD&A,
Item 8 Financial Statements...). Splitting on it lets retrieval filter by section and lets
answers cite "Apple 10-K FY2024, Item 7".
"""

from __future__ import annotations

import re
import warnings
from collections import Counter
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag, XMLParsedAsHTMLWarning

# Inline XBRL filings are XHTML; the lenient HTML parser handles them fine.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

ITEM_TITLES: dict[str, str] = {
    "1": "Business",
    "1A": "Risk Factors",
    "1B": "Unresolved Staff Comments",
    "1C": "Cybersecurity",
    "2": "Properties",
    "3": "Legal Proceedings",
    "4": "Mine Safety Disclosures",
    "5": "Market for Registrant's Common Equity",
    "6": "Reserved",
    "7": "Management's Discussion and Analysis",
    "7A": "Quantitative and Qualitative Disclosures About Market Risk",
    "8": "Financial Statements and Supplementary Data",
    "9": "Changes in and Disagreements with Accountants",
    "9A": "Controls and Procedures",
    "9B": "Other Information",
    "9C": "Disclosure Regarding Foreign Jurisdictions that Prevent Inspections",
    "10": "Directors, Executive Officers and Corporate Governance",
    "11": "Executive Compensation",
    "12": "Security Ownership",
    "13": "Certain Relationships and Related Transactions",
    "14": "Principal Accountant Fees and Services",
    "15": "Exhibits and Financial Statement Schedules",
    "16": "Form 10-K Summary",
}
ITEM_ORDER = list(ITEM_TITLES)

TABLE_START = "<<TABLE>>"
TABLE_END = "<</TABLE>>"

# "Item 1A." / "ITEM 7A:" / "Item 9 -" at the start of a line, or in the first cell of a
# table row (some filers lay headings out as tables). Longer labels come first so "1A" and
# "10" are not read as "1".
_ITEM_HEADING = re.compile(
    r"^[ \t]*(?:\|[ \t]*)?item[ \t\xa0]+(1a|1b|1c|7a|9a|9b|9c|1[0-6]|[1-9])\b[ \t]*[.:\-–—]?",
    re.IGNORECASE | re.MULTILINE,
)


# Quote marks and punctuation that show an "Item 7" line is a cross-reference in running
# text ('see "Item 7. Management's Discussion..."'), not a heading.
_REFERENCE_BEFORE = ('"', "\u201c", "(")
_REFERENCE_AFTER = ('"', "\u201d", ",", ".", ")", ";")


@dataclass(frozen=True)
class Section:
    item: str
    title: str
    text: str


def _cell_text(cell: Tag) -> str:
    return " ".join(cell.get_text(" ", strip=True).split()).replace("|", "\\|")


def table_to_markdown(table: Tag) -> str | None:
    """Markdown for a data table, or None for a layout table with no real grid.

    Filings split one number across cells ("$", "391,035", ")"), so empty cells are
    dropped and the remaining cells of each row are kept in order.
    """
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [_cell_text(td) for td in tr.find_all(["td", "th"])]
        cells = [c for c in cells if c and c != "$"]
        if cells:
            rows.append(cells)
    if sum(1 for r in rows if len(r) >= 2) < 2:
        return None
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def html_to_text(html: str) -> str:
    """Visible text of a filing, one block per line, tables as fenced Markdown."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "head"]):
        tag.decompose()
    # Inline XBRL documents carry a hidden header block of machine-readable data.
    for tag in soup.find_all(style=re.compile(r"display:\s*none", re.IGNORECASE)):
        tag.decompose()
    for tag in soup.find_all(re.compile(r"^ix:header$")):
        tag.decompose()

    for table in soup.find_all("table"):
        markdown = table_to_markdown(table)
        if markdown is None:
            table.replace_with("\n" + table.get_text(" ", strip=True) + "\n")
        else:
            table.replace_with(f"\n{TABLE_START}\n{markdown}\n{TABLE_END}\n")

    text = soup.get_text("\n")
    lines = [" ".join(line.replace("\xa0", " ").split()) for line in text.splitlines()]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _line_at(text: str, start: int) -> str:
    end = text.find("\n", start)
    return text[start : end if end != -1 else len(text)]


def _heading_matches(text: str) -> list[re.Match[str]]:
    """Item headings, without page running headers and cross-references.

    - Running headers: some filers repeat a bare "Item 7" line at the top of every page.
      A bare label line that occurs three or more times is treated as a page header.
    - Cross-references: 'see "Item 1. Business" above' can start a line once tags are
      turned into line breaks; a quote just before it or punctuation right after it
      gives it away.
    """
    matches = list(_ITEM_HEADING.finditer(text))
    bare = Counter(
        _line_at(text, m.start()).strip(" |.:")
        for m in matches
        if _line_at(text, m.start()).strip(" |.:").lower().startswith("item")
        and _line_at(text, m.start()).strip(" |.:").lower().replace("item", "", 1).strip()
        == m.group(1).lower()
    )
    kept = []
    for m in matches:
        line = _line_at(text, m.start())
        if bare.get(line.strip(" |.:"), 0) >= 3:
            continue
        before = text[: m.start()].rstrip()
        after = text[m.start() + len(line) :].lstrip()
        if before.endswith(_REFERENCE_BEFORE) or after.startswith(_REFERENCE_AFTER):
            continue
        kept.append(m)
    return kept


def split_items(text: str) -> list[Section]:
    """Split filing text into Items.

    Each Item heading appears at least twice: once in the table of contents and once
    at the start of the real section. For each Item we keep the longest span between
    its heading and the next heading, which is the real section.
    """
    matches = _heading_matches(text)
    if not matches:
        # No "Item N." headings at all (some banks file the annual report with only a
        # cross-reference index). The caller decides what to do with such a filing.
        return []
    best: dict[str, str] = {}
    for current, following in zip(matches, matches[1:] + [None], strict=True):
        item = current.group(1).upper()
        end = following.start() if following else len(text)
        body = text[current.end() : end].strip()
        if len(body) > len(best.get(item, "")):
            best[item] = body
    return [
        Section(item=item, title=ITEM_TITLES[item], text=best[item])
        for item in ITEM_ORDER
        if item in best
    ]


# Some filers (JPMorgan, among the large banks) file the annual report as an exhibit-like
# block and answer Items 7 and 8 with page references: "... appears on pages 52-167".
_POINTER = re.compile(
    r"\b(?:appears?|set forth|included)\b[^.]{0,80}\bpages?\s+\d"
    r"|\bincorporated\b[^.]{0,40}\bby reference\b",
    re.I,
)
# The MD&A heading or running header: a short line that starts with the name.
_MDNA_LINE = re.compile(
    r"^management[’']s discussion and analysis(?: of financial condition and results of "
    r"operations)?\s*$",
    re.I | re.M,
)
_AUDIT_LINE = re.compile(r"^report of independent registered public accounting firm", re.I | re.M)
_GLOSSARY_LINE = re.compile(r"^glossary of terms", re.I | re.M)
POINTER_MAX_CHARS = 3000


def remap_cross_reference(sections: list[Section]) -> list[Section]:
    """Move MD&A and the financial statements to Items 7 and 8 when the filing only points
    to them by page number and prints them inside another Item (in practice Item 15).

    The pointer text is kept at the top of each Item. Everything not moved stays where it
    was. Filings with the standard layout are returned unchanged.
    """
    by_item = {s.item: s for s in sections}
    mdna, statements = by_item.get("7"), by_item.get("8")
    if not mdna or not statements:
        return sections
    if len(mdna.text) > POINTER_MAX_CHARS or not _POINTER.search(mdna.text):
        return sections
    hosts = []
    for s in sections:
        start = _MDNA_LINE.search(s.text) if s.item not in ("7", "8") else None
        audit = _AUDIT_LINE.search(s.text, start.end()) if start else None
        if audit:
            hosts.append((len(s.text), s, start, audit))
    if not hosts:
        return sections
    _, host, start, audit = max(hosts, key=lambda h: h[0])
    text = host.text
    glossary = _GLOSSARY_LINE.search(text, audit.end())
    end = glossary.start() if glossary else len(text)

    moved = {
        "7": mdna.text + "\n\n" + text[start.start() : audit.start()].strip(),
        "8": statements.text + "\n\n" + text[audit.start() : end].strip(),
        host.item: (text[: start.start()] + "\n\n" + text[end:]).strip(),
    }
    return [Section(item=s.item, title=s.title, text=moved.get(s.item, s.text)) for s in sections]


def parse_10k(html: str) -> list[Section]:
    return remap_cross_reference(split_items(html_to_text(html)))
