"""Measure ingestion throughput on a running stack.

    python bench_ingest.py /tmp/docs --concurrency 8

Reports documents per minute from first upload to last READY, plus queue wait
and processing time percentiles from the attempt history.
"""

import argparse
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from docflow_client import Client

TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg"}


def p95(values: list[float]) -> float:
    return statistics.quantiles(values, n=20)[-1] if len(values) > 1 else values[0]


def seconds_between(start: str, end: str) -> float:
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--concurrency", type=int, default=8)
    args = parser.parse_args()
    files = sorted(p for p in args.directory.iterdir() if p.suffix in TYPES)

    client = Client()
    email, password = f"bench-{uuid.uuid4().hex[:10]}@docflow.dev", uuid.uuid4().hex
    client.sign_in(email, password)
    started = time.monotonic()
    with ThreadPoolExecutor(args.concurrency) as pool:
        ids = list(
            pool.map(lambda p: client.upload(p.name, p.read_bytes(), TYPES[p.suffix]), files)
        )
    uploaded = time.monotonic() - started
    client.sign_in(email, password)  # the access token may have expired
    statuses = client.wait_until_done(ids, timeout=3600)
    elapsed = time.monotonic() - started

    client.sign_in(email, password)
    waits, runs, attempts = [], [], 0
    for document_id in ids:
        detail = client.request("GET", f"/v1/documents/{document_id}")
        history = detail["history"]
        attempts += len(history)
        if history and history[-1]["finished_at"]:
            waits.append(seconds_between(detail["created_at"], history[0]["started_at"]))
            runs.append(seconds_between(history[-1]["started_at"], history[-1]["finished_at"]))

    ready = list(statuses.values()).count("READY")
    print(f"documents       {len(ids)} ({ready} ready, {len(ids) - ready} failed)")
    print(f"upload phase    {uploaded:.1f} s")
    print(f"total           {elapsed:.1f} s")
    print(f"throughput      {ready / elapsed * 60:.1f} docs/min")
    print(f"queue wait p95  {p95(waits):.2f} s")
    print(f"processing p50  {statistics.median(runs):.2f} s   p95 {p95(runs):.2f} s")
    print(f"attempts        {attempts}")


if __name__ == "__main__":
    main()
