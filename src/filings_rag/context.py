"""Contextual headers for chunks, added when the index is built.

A table chunk on its own is a grid of numbers: "| Total net sales | 383,285 | 394,328 |".
Nothing in it says which company, which statement, or that the figures are in millions,
so neither keyword nor vector search can tell that it answers "What was Apple's revenue?",
and the answer model cannot tell the unit. Each chunk gets a short header: the filing and
Item it comes from and, for a table, the caption printed just above it (usually the
statement name and "(In millions)"). The header is embedded, keyword-indexed and shown to
the answer model with the chunk text; the chunk text itself is unchanged.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

# Running page footers and headers, e.g. "Apple Inc. | 2023 Form 10-K | 27" or "42".
_PAGE_FURNITURE = re.compile(
    r"(\|\s*(?:19|20)\d{2}\s+Form\s+10-K\s*\|)"  # "Apple Inc. | 2023 Form 10-K | 27"
    r"|(/(?:19|20)\d{2}\s+Form\s+10-K\b)"  # "JPMorgan Chase & Co./2024 Form 10-K 172"
    r"|^\s*(?:Page\s+)?\d{1,3}\s*$|^table of contents$",
    re.IGNORECASE,
)
CAPTION_MAX_CHARS = 300


def caption_from(previous_text: str, company_name: str) -> str:
    """The last few meaningful lines of the text printed above a table."""
    lines: list[str] = []
    for line in reversed(previous_text.strip().splitlines()):
        line = line.strip()
        if not line or _PAGE_FURNITURE.search(line) or line == company_name:
            if lines:
                break  # furniture between paragraphs ends the caption
            continue
        lines.insert(0, line)
        if len(" ".join(lines)) >= 150 or len(lines) == 3:
            break
    caption = " ".join(lines)
    return caption[-CAPTION_MAX_CHARS:]


def header(chunk: dict) -> str:
    return (
        f"{chunk['company_name']} ({chunk['ticker']}) 10-K, fiscal year {chunk['fiscal_year']}, "
        f"Item {chunk['item']}: {chunk['item_title']}."
    )


def add_context(chunks: Iterable[dict]) -> list[dict]:
    """Copies of the chunks, in order, each with a "context" string.

    Chunks must be in filing order (as ingestion writes them), so a table's caption is the
    chunk before it in the same Item. A table that follows another table keeps its caption.
    """
    out: list[dict] = []
    previous: dict | None = None
    previous_caption = ""
    for chunk in chunks:
        context = header(chunk)
        same_section = previous is not None and (
            previous["accession_number"],
            previous["item"],
        ) == (chunk["accession_number"], chunk["item"])
        caption = ""
        if chunk["kind"] == "table" and same_section:
            if previous["kind"] == "table":
                caption = previous_caption
            else:
                caption = caption_from(previous["text"], chunk["company_name"])
            if caption:
                context += f" Table: {caption}"
        out.append({**chunk, "context": context})
        previous, previous_caption = chunk, caption
    return out
