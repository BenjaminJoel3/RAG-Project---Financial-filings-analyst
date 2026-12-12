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

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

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
PAGE_BREAK = "<<PAGE>>"
_PAGE_BREAK_STYLE = re.compile(r"page-break-(after|before)\s*:\s*always", re.I)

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
_REFERENCE_AFTER = ('"', "\u201d", ",", ".", ")", ";", ":")
# "... discussed under Item 1A. Risk Factors of this Annual Report on Form 10-K"
# "... see Item 1 on page 2\nof this Form 10-K": the sentence goes on after a line break.
_REFERENCE_IN_LINE = re.compile(
    r"\b(?:(?:of|in) this (?:annual )?(?:report|form)|on pages?\s+\d)", re.I
)
_REFERENCE_CONTINUES = re.compile(r"(?:of|in) this (?:annual )?(?:report|form)\b", re.I)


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


def html_to_text(html: str, mark_pages: bool = False) -> str:
    """Visible text of a filing, one block per line, tables as fenced Markdown.

    With mark_pages, a PAGE_BREAK line stands where the filing breaks pages when printed.
    """
    soup = BeautifulSoup(html, "lxml")
    if mark_pages:
        for tag in soup.find_all(style=_PAGE_BREAK_STYLE):
            marker = NavigableString(f"\n{PAGE_BREAK}\n")
            if "after" in _PAGE_BREAK_STYLE.search(tag["style"]).group(1).lower():
                tag.insert_after(marker)
            else:
                tag.insert_before(marker)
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
        if _REFERENCE_IN_LINE.search(line) or _REFERENCE_CONTINUES.match(after):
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


# Filings with no "Item N." headings (Citigroup, Morgan Stanley) print a Form 10-K
# cross-reference index instead: each Item with the printed pages that answer it.
_INDEX_ITEM = re.compile(r"^(1a|1b|1c|7a|9a|9b|9c|1[0-6]|[1-9])\.?$", re.I)
_PAGE_RANGE = r"\d{1,3}(?:\s*[–—-]\s*\d{1,3})?"
_PAGE_SPEC = re.compile(rf"^{_PAGE_RANGE}(?:\s*,\s*{_PAGE_RANGE})*\s*,?\s*\**$")
_ROMAN_PART = {"I", "II", "III", "IV"}
INDEX_MAX_PAGE = 5  # the index sits right after the cover page
# Printed page numbers: "27", "5 December 2024 Form 10-K", "December 2024 Form 10-K 102".
_PAGE_NUMBER = (
    re.compile(r"^(?:page\s+)?(\d{1,3})$", re.I),
    re.compile(r"^(\d{1,3})\s.*\bform 10-k$", re.I),
    re.compile(r"\bform 10-k\s+(\d{1,3})$", re.I),
)
# Where index ranges overlap (a bank's "Business" lists pages inside MD&A), a page goes to
# the first Item here that claims it. Item 1 comes last because it is the catch-all.
_CLAIM_ORDER = ["7", "8", "1A", "7A", "1C", "9A", "5", "3", "2"]
_CLAIM_ORDER += [i for i in ITEM_ORDER if i not in _CLAIM_ORDER and i != "1"] + ["1"]


def _page_number(page: str) -> tuple[int | None, str]:
    """The printed page number in the page footer, and the page without that line."""
    lines = page.strip().split("\n")
    for back in range(1, min(3, len(lines)) + 1):
        line = lines[-back].strip()
        for pattern in _PAGE_NUMBER:
            m = pattern.search(line)
            if m:
                return int(m.group(1)), "\n".join(lines[:-back] + lines[len(lines) - back + 1 :])
    return None, page.strip()


def _parse_page_spec(spec: str) -> list[tuple[int, int | None]]:
    """'7–32, 70–129' -> [(7, 32), (70, 129)]; a bare '25' -> [(25, None)]."""
    out: list[tuple[int, int | None]] = []
    for part in re.findall(_PAGE_RANGE, spec):
        numbers = [int(n) for n in re.findall(r"\d+", part)]
        out.append((numbers[0], numbers[1] if len(numbers) > 1 else None))
    return out


def _index_entries(pages: list[str]) -> dict[str, list[tuple[int, int | None]]]:
    """Item -> printed page spans, from cross-reference index tables near the front."""
    front = "\n".join(pages[:INDEX_MAX_PAGE])
    entries: dict[str, list[tuple[int, int | None]]] = {}
    for table in re.findall(rf"{TABLE_START}\n(.*?)\n{TABLE_END}", front, re.S):
        found: dict[str, list[tuple[int, int | None]]] = {}
        last, wrapped = None, False
        for row in table.split("\n"):
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            cells = [c for c in cells if c and c != "---" and c.upper() not in _ROMAN_PART]
            if not cells:
                continue
            at = next((i for i, c in enumerate(cells) if _INDEX_ITEM.match(c)), None)
            if last and wrapped and all(_PAGE_SPEC.match(c) for c in cells):
                # A long page list ("4–32, 130–135,") wrapped onto the next row.
                specs = cells
            elif at is not None:
                specs = [c for c in cells[at + 1 :] if _PAGE_SPEC.match(c)]
                last = _INDEX_ITEM.match(cells[at]).group(1).upper() if specs else None
                if last:
                    found.setdefault(last, [])
            else:
                last, specs = None, []
            if last:
                for spec in specs:
                    found[last] += _parse_page_spec(spec)
            wrapped = bool(specs) and specs[-1].rstrip(" *").endswith(",")
        # The index starts with a table of at least three Items; it may go on in the
        # next tables.
        if len(found) >= 3 or (entries and len(found) >= 2):
            for item, spans in found.items():
                entries.setdefault(item, []).extend(spans)
    return entries


def split_by_page_index(text: str) -> list[Section]:
    """Split a filing without Item headings using its cross-reference index.

    text must come from html_to_text(..., mark_pages=True). Each Item gets the pages its
    index row names. When the index gives only each Item's first page, an Item runs to the
    page before the next Item starts. Returns [] when no index or page numbers are found.
    """
    pages = text.split(PAGE_BREAK)
    entries = _index_entries(pages)
    if len(entries) < 2:
        return []

    # Printed page number of every physical page. Pages without a readable footer take
    # their number from the nearest numbered page before them. Numbering that falls back
    # (exhibits that start again at 1) ends the mapping.
    numbered = [_page_number(p) for p in pages]
    printed: list[int | None] = []
    previous = None
    for number, _ in numbered:
        if number is None and previous is not None:
            number = previous + 1
        if number is not None and previous is not None and number < previous:
            break
        printed.append(number)
        previous = number if number is not None else previous
    if not any(printed):
        return []
    bodies = [body for _, body in numbered[: len(printed)]]
    last_page = max(n for n in printed if n is not None)

    has_ranges = any(end is not None for spans in entries.values() for _, end in spans)
    starts = sorted({start for spans in entries.values() for start, _ in spans})
    spans_by_item: dict[str, list[tuple[int, int]]] = {}
    for item, spans in entries.items():
        resolved = []
        for start, end in spans:
            if end is None:
                if has_ranges:
                    end = start
                else:
                    later = [s for s in starts if s > start]
                    end = later[0] - 1 if later else last_page
            resolved.append((start, end))
        spans_by_item[item] = resolved

    claimed: dict[int, str] = {}
    for item in _CLAIM_ORDER:
        for start, end in spans_by_item.get(item, []):
            for i, number in enumerate(printed):
                if number is not None and start <= number <= end and i not in claimed:
                    claimed[i] = item
    # Pages no index row names (Citigroup's "Capital Resources", or statements that start a
    # page or two before the range printed for Item 8) go with the Item before them, or with
    # Item 8 when they lead straight into it. Pages before the first and after the last
    # named page (cover, index, signatures) are left out.
    if claimed:
        first, last = min(claimed), max(claimed)
        previous_item = claimed[first]
        for i in range(first, last + 1):
            if i in claimed:
                previous_item = claimed[i]
                continue
            following = claimed[min(j for j in claimed if j > i)]
            claimed[i] = "8" if following == "8" else previous_item
    texts: dict[str, list[str]] = {}
    for i in sorted(claimed):
        if bodies[i].strip():
            texts.setdefault(claimed[i], []).append(bodies[i].strip())
    return [
        Section(item=item, title=ITEM_TITLES[item], text="\n\n".join(texts[item]))
        for item in ITEM_ORDER
        if item in texts
    ]


def parse_10k(html: str) -> list[Section]:
    sections = split_items(html_to_text(html))
    if not sections:
        sections = split_by_page_index(html_to_text(html, mark_pages=True))
    return remap_cross_reference(sections)
