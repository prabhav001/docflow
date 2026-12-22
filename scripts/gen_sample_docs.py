"""Generate the benchmark dataset: 70% text PDFs (1-30 pages), 30% scanned images.

python gen_sample_docs.py --count 1000 --out /tmp/docs
"""

import argparse
import random
from pathlib import Path

from make_docs import scanned_image, text_pdf
from sample_content import CORPUS


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    rng = random.Random(args.seed)  # noqa: S311 - reproducible data, not security
    bodies = list(CORPUS.values())
    args.out.mkdir(parents=True, exist_ok=True)
    scanned = round(args.count * 0.3)
    for index in range(args.count):
        header = f"Document {args.seed}-{index:05d}."  # makes every file unique
        if index < scanned:
            path = args.out / f"scan-{index:05d}.png"
            path.write_bytes(scanned_image(f"{header} {rng.choice(bodies)}"))
        else:
            pages = [
                f"{header} Page {n + 1}. " + " ".join(rng.sample(bodies, 6))
                for n in range(rng.randint(1, 30))
            ]
            (args.out / f"report-{index:05d}.pdf").write_bytes(text_pdf(pages))
    print(f"wrote {args.count} documents to {args.out}")


if __name__ == "__main__":
    main()
