"""Create the demo account and 50 sample documents: make seed"""

from docflow_client import Client
from make_docs import scanned_image, text_pdf
from sample_content import CORPUS, SCANNED_NOTES

EMAIL = "demo@docflow.dev"
PASSWORD = "demo-password"  # noqa: S105 - local demo account


def main() -> None:
    client = Client()
    client.sign_in(EMAIL, PASSWORD)
    ids = [
        client.upload(f"{name}.pdf", text_pdf([body]), "application/pdf")
        for name, body in CORPUS.items()
    ]
    ids += [
        client.upload(f"delivery-{i}.png", scanned_image(note), "image/png")
        for i, note in enumerate(SCANNED_NOTES)
    ]
    # The first document of a fresh worker can be slow while models load.
    statuses = list(client.wait_until_done(ids).values())
    print(f"seeded {statuses.count('READY')} ready, {statuses.count('FAILED')} failed")
    print(f"sign in as {EMAIL} / {PASSWORD}")
    if statuses.count("FAILED"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
