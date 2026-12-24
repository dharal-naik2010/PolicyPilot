"""CLI: index policy PDFs into the vector DB.

python -m policypilot.ingest data/*.pdf
"""

import sys
import time

from policypilot.vectorstore import index_pdf


def main(paths: list[str]) -> None:
    if not paths:
        sys.exit("usage: python -m policypilot.ingest <pdf> [<pdf> ...]")
    for path in paths:
        start = time.perf_counter()
        n = index_pdf(path)
        print(f"indexed {n:4d} chunks from {path} in {time.perf_counter() - start:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
