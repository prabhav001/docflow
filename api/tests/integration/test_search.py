from docflow_contracts.embedding import HashEmbedder
from sqlalchemy import text

from app.db import SessionLocal

PAGES = [
    "The quarterly revenue grew because subscription renewals increased.",
    "Employees may carry forward unused annual leave into the next year.",
    "The turbine bearing failed after prolonged vibration and overheating.",
]


async def index(account, texts: list[str], filename: str = "doc.pdf") -> str:
    document_id = await account.upload(b"%PDF-1.4 " + filename.encode())
    vectors = HashEmbedder().embed(texts)
    async with SessionLocal() as session, session.begin():
        for page, (content, vector) in enumerate(zip(texts, vectors, strict=True), start=1):
            await session.execute(
                text(
                    "INSERT INTO chunks (document_id, workspace_id, page, ordinal, text, embedding)"
                    " VALUES (:d, :w, :p, :o, :t, CAST(:e AS vector))"
                ),
                {
                    "d": document_id,
                    "w": account.workspace_id,
                    "p": page,
                    "o": page - 1,
                    "t": content,
                    "e": str(vector),
                },
            )
    return document_id


async def run(account, q: str, mode: str) -> list[dict[str, object]]:
    response = await account.client.get("/v1/search", params={"q": q, "mode": mode})
    assert response.status_code == 200, response.text
    return response.json()["hits"]


async def test_each_mode_finds_the_right_page(alice):
    document_id = await index(alice, PAGES)
    for mode in ("keyword", "semantic", "hybrid"):
        top = (await run(alice, "annual leave", mode))[0]
        assert (top["document_id"], top["page"]) == (document_id, 2), mode
        assert top["filename"] == "report.pdf"
    highlighted = [
        p["text"] for p in (await run(alice, "annual leave", "keyword"))[0]["snippet"] if p["match"]
    ]
    assert highlighted == ["annual", "leave"]


async def test_keyword_mode_returns_nothing_for_absent_words(alice):
    await index(alice, PAGES)
    assert await run(alice, "xylophone", "keyword") == []


async def test_results_never_cross_workspaces(alice, bob):
    await index(alice, PAGES)
    for mode in ("keyword", "semantic", "hybrid"):
        assert await run(bob, "annual leave", mode) == []


async def test_document_html_is_returned_as_plain_text(alice):
    await index(alice, ["<script>alert(1)</script> payroll summary"])
    [hit] = await run(alice, "payroll", "keyword")
    assert "".join(p["text"] for p in hit["snippet"]).count("<script>") <= 1
    assert [p["text"] for p in hit["snippet"] if p["match"]] == ["payroll"]


async def test_small_workspace_is_not_starved_by_a_large_one(alice, bob):
    """Filtered HNSW must still return the small tenant's rows (ADR-0004)."""
    await index(bob, [f"annual leave policy number {i}" for i in range(400)], "big.pdf")
    await index(alice, ["annual leave is described here"], "small.pdf")
    assert len(await run(alice, "annual leave", "semantic")) == 1
