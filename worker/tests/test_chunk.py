import pytest

from worker.pipeline.chunk import chunk_pages


def words(n: int, prefix: str = "w") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_short_page_is_one_chunk():
    chunks = chunk_pages([words(10)], size=400, overlap=50)
    assert len(chunks) == 1
    assert chunks[0].page == 1
    assert chunks[0].ordinal == 0


def test_windows_overlap():
    chunks = chunk_pages([words(10)], size=4, overlap=2)
    texts = [c.text.split() for c in chunks]
    assert texts[0] == ["w0", "w1", "w2", "w3"]
    assert texts[1][:2] == texts[0][2:]  # 2 shared words
    assert texts[-1][-1] == "w9"  # nothing dropped at the end


def test_chunks_never_cross_pages_and_ordinals_are_global():
    chunks = chunk_pages([words(5, "a"), "", words(5, "b")], size=4, overlap=1)
    assert {c.page for c in chunks} == {1, 3}
    assert all(c.text.startswith("a") for c in chunks if c.page == 1)
    assert all(c.text.startswith("b") for c in chunks if c.page == 3)
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (4, 4), (4, -1)])
def test_invalid_parameters_rejected(size, overlap):
    with pytest.raises(ValueError):
        chunk_pages(["x"], size=size, overlap=overlap)
