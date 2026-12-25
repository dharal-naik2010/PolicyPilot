"""Make sure the public policies are downloaded and indexed (used by the app and CI).

On a fresh machine this downloads the official PDF, chunks it, and indexes it. The
committed embeddings cache (data/embeddings_cache.json) supplies the vectors, so a cold
start makes no embedding API calls as long as the PDF's text hasn't changed.

    python -m policypilot.bootstrap
"""

import urllib.request
from pathlib import Path

from policypilot.config import DEFAULT_SOURCE
from policypilot.vectorstore import index_pdf, list_sources

DATA_DIR = Path("data")
KNOWN_POLICIES = {
    "ReAssure30_Policy_Wordings": "https://transactions.nivabupa.com/pages/doc/policy_wording/ReAssure30_Policy_Wordings.pdf",
    "01-FHO-Insurance-policy-wordings": "https://www.idfcfirstbank.com/content/dam/idfcfirstbank/pdf/insurance/01-FHO-Insurance-policy-wordings.pdf",
}


def ensure_policy(source: str = DEFAULT_SOURCE) -> Path:
    path = DATA_DIR / f"{source}.pdf"
    if not path.exists():
        DATA_DIR.mkdir(exist_ok=True)
        request = urllib.request.Request(
            KNOWN_POLICIES[source], headers={"User-Agent": "Mozilla/5.0 PolicyPilot"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            path.write_bytes(response.read())
    return path


def ensure_index(source: str = DEFAULT_SOURCE) -> bool:
    """Index the policy as a public source if it isn't there yet. True if it indexed now.

    Also re-indexes copies made before chunks carried an `owner` (they're invisible to the
    public listing); vectors come from the cache, so that costs no API calls.
    """
    if source in list_sources():  # public sources only
        return False
    index_pdf(ensure_policy(source))
    return True


def ensure_all() -> None:
    """Index every known public policy (vectors come from the committed cache)."""
    for source in KNOWN_POLICIES:
        ensure_index(source)


if __name__ == "__main__":
    ensure_all()
    print("public policies:", list_sources())
