"""End-to-end check against a running stack: make smoke

Covers the path no unit test can: real browser-style upload to object storage,
relay, queue, worker (text and OCR), search, tenant isolation and a bad file.
"""

import uuid

from docflow_client import ApiError, Client
from make_docs import scanned_image, text_pdf


def account() -> Client:
    client = Client()
    client.sign_in(f"smoke-{uuid.uuid4().hex[:10]}@docflow.dev", uuid.uuid4().hex)
    return client


def expect_status(status: int, client: Client, method: str, path: str) -> None:
    try:
        client.request(method, path)
    except ApiError as error:
        assert error.status == status, f"{method} {path}: {error}"
        return
    raise AssertionError(f"{method} {path} succeeded, expected {status}")


def main() -> None:
    alice, bob = account(), account()
    tag = uuid.uuid4().hex[:8]
    pdf = alice.upload(
        "policy.pdf",
        text_pdf([f"Annual leave policy {tag}.", "Travel expense rules."]),
        "application/pdf",
    )
    scan = alice.upload("scan.png", scanned_image("Warranty certificate"), "image/png")
    broken = alice.upload("broken.pdf", b"%PDF-1.7 not really " + tag.encode(), "application/pdf")

    statuses = alice.wait_until_done([pdf, scan, broken], timeout=300)
    assert statuses == {pdf: "READY", scan: "READY", broken: "FAILED"}, statuses

    for mode in ("keyword", "semantic", "hybrid"):
        hits = alice.search("travel expenses", mode)
        assert hits[0]["document_id"] == pdf and hits[0]["page"] == 2, (mode, hits[:2])
        assert bob.search("travel expenses", mode) == [], f"tenant leak in {mode}"
    assert alice.search("warranty", "keyword")[0]["document_id"] == scan, "OCR text not found"

    expect_status(404, bob, "GET", f"/v1/documents/{pdf}")
    expect_status(404, bob, "DELETE", f"/v1/documents/{pdf}")
    alice.token = alice.request("POST", "/v1/auth/refresh")["access_token"]
    alice.request("DELETE", f"/v1/documents/{pdf}")
    expect_status(404, alice, "GET", f"/v1/documents/{pdf}")
    print("smoke test passed")


if __name__ == "__main__":
    main()
