"""Split page text into overlapping chunks that never cross a page boundary.

Keeping every chunk inside one page means each chunk has exactly one page number,
so citations like [manual.pdf p.42] are always precise (see DECISIONS.md D005).
"""

import re

_WHITESPACE = re.compile(r"[ \t\r\f\v]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")


def clean_text(text: str) -> str:
    """Collapse runs of spaces and blank lines; PDF extraction produces lots of both.

    Also replaces NUL characters, which some PDFs contain and Postgres text cannot store.
    """
    text = text.replace("\x00", " ")
    text = _WHITESPACE.sub(" ", text)
    text = _BLANK_LINES.sub("\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def chunk_page(text: str, max_chars: int = 3200, overlap_chars: int = 400) -> list[str]:
    """Chunk one page's text.

    Cuts prefer a paragraph break, then a line break, then a sentence end, then a space,
    so chunks rarely split mid-word. Consecutive chunks overlap by about ``overlap_chars``
    so a fact sitting on a cut is still whole in one of them.
    """
    if overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be smaller than max_chars")
    text = clean_text(text)
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            end = _best_cut(text, start, end)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        # Step back for overlap, but always move forward.
        next_start = max(end - overlap_chars, start + 1)
        # Start the next chunk at a word boundary.
        space = text.find(" ", next_start, end)
        start = space + 1 if space != -1 else next_start
    return chunks


def _best_cut(text: str, start: int, end: int) -> int:
    window_floor = start + (end - start) // 2  # never cut in the first half of a chunk
    for sep in ("\n\n", "\n", ". ", " "):
        pos = text.rfind(sep, window_floor, end)
        if pos != -1:
            return pos + len(sep)
    return end
