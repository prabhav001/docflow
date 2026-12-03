"""Split extracted page text into overlapping chunks that never cross page boundaries."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    page: int  # 1-based page number
    ordinal: int  # position of the chunk within the whole document, 0-based
    text: str


def chunk_pages(pages: list[str], size: int = 400, overlap: int = 50) -> list[Chunk]:
    """Chunk each page into windows of ``size`` words with ``overlap`` words shared.

    Keeping chunks inside a page means every search hit can cite an exact page.
    """
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and smaller than size")

    chunks: list[Chunk] = []
    step = size - overlap
    for page_number, page_text in enumerate(pages, start=1):
        words = page_text.split()
        if not words:
            continue
        start = 0
        while True:
            window = words[start : start + size]
            chunks.append(Chunk(page=page_number, ordinal=len(chunks), text=" ".join(window)))
            if start + size >= len(words):
                break
            start += step
    return chunks
