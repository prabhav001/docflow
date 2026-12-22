"""Keyword, semantic and hybrid search, always inside one workspace.

Hybrid merges the two rankings with Reciprocal Rank Fusion (k = 60), which needs
no tuning of the two incomparable score scales.
"""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import SearchHit, SearchMode, SnippetPart

CANDIDATES = 50
# Private-use characters mark matches. The worker strips them from document text,
# and the client gets structured parts, so no HTML from a document is ever rendered.
START, STOP = "\ue000", "\ue001"

_KEYWORD_CTE = """
  SELECT id, row_number() OVER (ORDER BY rank DESC, id) AS r FROM (
    SELECT c.id, ts_rank_cd(c.tsv, q) AS rank
    FROM chunks c, websearch_to_tsquery('english', :q) q
    WHERE c.workspace_id = :ws AND c.tsv @@ q
    ORDER BY rank DESC, c.id LIMIT :candidates
  ) top
"""

_SEMANTIC_CTE = """
  SELECT id, row_number() OVER (ORDER BY distance, id) AS r FROM (
    SELECT id, embedding <=> CAST(:qvec AS vector) AS distance
    FROM chunks
    WHERE workspace_id = :ws
    ORDER BY embedding <=> CAST(:qvec AS vector) LIMIT :candidates
  ) nearest
"""

_EMPTY_CTE = "SELECT NULL::bigint AS id, NULL::bigint AS r WHERE false"


def build_query(mode: SearchMode) -> str:
    keyword = _KEYWORD_CTE if mode != "semantic" else _EMPTY_CTE
    semantic = _SEMANTIC_CTE if mode != "keyword" else _EMPTY_CTE
    return f"""
WITH kw AS ({keyword}), sem AS ({semantic}),
fused AS (
  SELECT COALESCE(kw.id, sem.id) AS id,
         COALESCE(1.0 / (60 + kw.r), 0) + COALESCE(1.0 / (60 + sem.r), 0) AS score
  FROM kw FULL OUTER JOIN sem ON kw.id = sem.id
  ORDER BY score DESC, id
  LIMIT :limit
)
SELECT c.document_id, d.filename, c.page, fused.score,
       ts_headline('english', c.text, websearch_to_tsquery('english', :q), :headline) AS snippet
FROM fused
JOIN chunks c ON c.id = fused.id
JOIN documents d ON d.id = c.document_id
ORDER BY fused.score DESC, c.id
"""  # noqa: S608 - only fixed SQL fragments are interpolated; values are bound


def split_snippet(snippet: str) -> list[SnippetPart]:
    parts: list[SnippetPart] = []
    for index, piece in enumerate(snippet.split(START)):
        if index == 0:
            matched, rest = "", piece
        else:
            matched, _, rest = piece.partition(STOP)
        if matched:
            parts.append(SnippetPart(text=matched, match=True))
        if rest:
            parts.append(SnippetPart(text=rest, match=False))
    return parts


async def search(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    query: str,
    mode: SearchMode,
    vector: list[float] | None,
    limit: int,
) -> list[SearchHit]:
    params: dict[str, object] = {
        "ws": workspace_id,
        "q": query,
        "limit": limit,
        "headline": (f"StartSel={START}, StopSel={STOP}, MaxWords=35, MinWords=15, MaxFragments=2"),
    }
    if mode != "semantic":
        params["candidates"] = CANDIDATES
    if mode != "keyword":
        assert vector is not None
        params["candidates"] = CANDIDATES
        params["qvec"] = "[" + ",".join(f"{v:.7f}" for v in vector) + "]"
        # A filtered HNSW scan can return too few rows; keep scanning (ADR-0004).
        await session.execute(text("SET LOCAL hnsw.ef_search = 100"))
        await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    rows = await session.execute(text(build_query(mode)), params)
    return [
        SearchHit(
            document_id=row.document_id,
            filename=row.filename,
            page=row.page,
            score=float(row.score),
            snippet=split_snippet(row.snippet),
        )
        for row in rows
    ]
