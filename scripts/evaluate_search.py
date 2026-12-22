"""Compare keyword, semantic and hybrid search on the sample corpus: make eval

Uploads the corpus into a fresh account, runs the 20 queries in each mode and
prints recall@k and mean reciprocal rank at document level.
"""

import uuid

from docflow_client import Client
from make_docs import text_pdf
from sample_content import CORPUS, QUERIES

MODES = ("keyword", "semantic", "hybrid")
CUTOFFS = (1, 3, 10)


def ranked_documents(hits: list[dict[str, object]]) -> list[str]:
    seen: list[str] = []
    for hit in hits:
        name = str(hit["filename"]).removesuffix(".pdf")
        if name not in seen:
            seen.append(name)
    return seen


def main() -> None:
    client = Client()
    client.sign_in(f"eval-{uuid.uuid4().hex[:10]}@docflow.dev", uuid.uuid4().hex)
    ids = [
        client.upload(f"{name}.pdf", text_pdf([body]), "application/pdf")
        for name, body in CORPUS.items()
    ]
    statuses = client.wait_until_done(ids)
    assert set(statuses.values()) == {"READY"}, "some corpus documents failed"

    print(f"{len(CORPUS)} documents, {len(QUERIES)} queries\n")
    print("| Mode | " + " | ".join(f"recall@{k}" for k in CUTOFFS) + " | MRR@10 |")
    print("|---|" + "---|" * (len(CUTOFFS) + 1))
    for mode in MODES:
        ranks: list[int | None] = []
        for query, expected in QUERIES:
            names = ranked_documents(client.search(query, mode, limit=10))
            ranks.append(names.index(expected) + 1 if expected in names else None)
        recalls = [sum(r is not None and r <= k for r in ranks) / len(ranks) for k in CUTOFFS]
        mrr = sum(1 / r for r in ranks if r) / len(ranks)
        print(f"| {mode} | " + " | ".join(f"{v:.2f}" for v in [*recalls, mrr]) + " |")


if __name__ == "__main__":
    main()
