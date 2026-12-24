"""Turn a policy PDF into clause-level chunks with page numbers.

Strategy: split at numbered clause headings (e.g. "2.1.41."), so a chunk is one
whole clause and its number becomes the citation. Clauses longer than MAX_CHARS
(and unnumbered annexures glued onto the last clause) are split further at line
breaks, each part keeping its own page number. Documents without numbered clauses fall
back to size-capped chunks per page, cited by page ("p4").
"""

import bisect
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

MAX_CHARS = 1500
MIN_CLAUSES = 5  # fewer numbered headings than this → fall back to page-based chunks
REPEATED_LINE_RATIO = 0.6  # a line on >=60% of pages is a header/footer
# A clause heading: "2.1.41. Specific..." or "5.1.3. 30-day waiting period". The heading
# must start with a capital or a number+word, so table values like "2.5 30%" don't match.
CLAUSE_START = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+(?=[A-Z]|\d+[- ]?[A-Za-z])", re.MULTILINE)


@dataclass(frozen=True)
class Chunk:
    id: str  # unique within a document, e.g. "5.1.2" or "5.1.2#2"
    clause_id: str  # the policy's own clause number, used for citations
    page: int  # 1-based page where this chunk starts
    text: str


def load_pages(path: str | Path) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(str(path)).pages]


def strip_repeated_lines(pages: list[str]) -> list[str]:
    """Remove running headers/footers: lines that repeat on most pages."""
    if len(pages) < 3:
        return pages
    counts = Counter(
        line.strip() for page in pages for line in set(page.splitlines()) if line.strip()
    )
    threshold = REPEATED_LINE_RATIO * len(pages)
    repeated = {line for line, n in counts.items() if n >= threshold}
    return [
        "\n".join(line for line in page.splitlines() if line.strip() not in repeated)
        for page in pages
    ]


def _split_span(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Cut text[start:end] into windows of at most MAX_CHARS, preferring line breaks."""
    spans = []
    while end - start > MAX_CHARS:
        cut = text.rfind("\n", start, start + MAX_CHARS)
        if cut <= start:
            cut = start + MAX_CHARS
        spans.append((start, cut))
        start = cut
    spans.append((start, end))
    return spans


def _chunk_by_page(pages: list[str]) -> list[Chunk]:
    """Fallback for documents without numbered clauses: size-capped windows per page."""
    chunks: list[Chunk] = []
    for page_num, text in enumerate(pages, start=1):
        for part, (s, e) in enumerate(_split_span(text, 0, len(text)), start=1):
            piece = text[s:e].strip()
            if piece:
                chunks.append(
                    Chunk(
                        id=f"p{page_num}#{part}",
                        clause_id=f"p{page_num}",
                        page=page_num,
                        text=piece,
                    )
                )
    return chunks


def chunk_pages(pages: list[str], min_clauses: int = MIN_CLAUSES) -> list[Chunk]:
    full_text, page_starts = "", []
    for text in pages:
        page_starts.append(len(full_text))
        full_text += text + "\n"

    matches = list(CLAUSE_START.finditer(full_text))
    if len(matches) < min_clauses:
        return _chunk_by_page(pages)
    chunks: list[Chunk] = []
    for i, match in enumerate(matches):
        clause_id = match.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
        spans = _split_span(full_text, match.start(), end)
        for part, (s, e) in enumerate(spans, start=1):
            text = full_text[s:e].strip()
            if not text:
                continue
            if part > 1:
                text = f"[Clause {clause_id}, continued] {text}"
            chunks.append(
                Chunk(
                    id=clause_id if len(spans) == 1 else f"{clause_id}#{part}",
                    clause_id=clause_id,
                    page=bisect.bisect_right(page_starts, s),
                    text=text,
                )
            )
    return chunks


def chunk_pdf(path: str | Path) -> list[Chunk]:
    return chunk_pages(strip_repeated_lines(load_pages(path)))
