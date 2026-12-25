"""Embed clause chunks with Gemini and store/search them in a local Chroma DB.

Visibility: every chunk carries an `owner`. Pre-loaded insurer policies are owner
"public" and visible to everyone. A user's upload is owned by their browser session's
random id, is listed only for that session, and is purged after PRIVATE_TTL_S.
"""

import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

import chromadb
from google.genai import types

from policypilot.chunking import Chunk, chunk_pdf
from policypilot.config import (
    CHROMA_DIR,
    COLLECTION,
    EMBED_CACHE,
    EMBED_DIM,
    EMBED_MODEL,
    QUERY_EMBED_CACHE,
    get_client,
)

EMBED_BATCH = 45
EMBED_TEXTS_PER_MINUTE = 90  # free tier allows 100/min; keep a margin
PUBLIC = "public"
PRIVATE_PREFIX = "upload-"
PRIVATE_TTL_S = 2 * 60 * 60  # uploads are deleted after 2 hours


@dataclass(frozen=True)
class Hit:
    source: str  # document name, e.g. "ReAssure30_Policy_Wordings"
    clause_id: str
    page: int
    text: str
    distance: float  # cosine distance: 0 = identical meaning, larger = less related


def _cache_key(text: str, task_type: str) -> str:
    return hashlib.sha256(f"{EMBED_MODEL}|{EMBED_DIM}|{task_type}|{text}".encode()).hexdigest()


def _cache_file(task_type: str) -> Path:
    # Document vectors are committed (cold starts need them); query vectors stay local.
    return Path(EMBED_CACHE if task_type == "RETRIEVAL_DOCUMENT" else QUERY_EMBED_CACHE)


def _load_cache(task_type: str) -> dict[str, list[float]]:
    path = _cache_file(task_type)
    return json.loads(path.read_text()) if path.exists() else {}


def _save_cache(cache: dict[str, list[float]], task_type: str) -> None:
    path = _cache_file(task_type)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache))


def embed(texts: list[str], task_type: str, use_cache: bool = True) -> list[list[float]]:
    """task_type is RETRIEVAL_DOCUMENT for chunks, RETRIEVAL_QUERY for questions.

    Cached on disk by text hash. Uncached texts are sent in batches, throttled so we
    stay under the free tier's per-minute limit (every text in a batch counts).
    use_cache=False (private uploads) neither reads nor writes the cache files.
    """
    cache = _load_cache(task_type) if use_cache else {}
    keys = [_cache_key(t, task_type) for t in texts]
    missing = [(k, t) for k, t in dict(zip(keys, texts, strict=True)).items() if k not in cache]

    for i in range(0, len(missing), EMBED_BATCH):
        if i > 0:
            time.sleep(EMBED_BATCH / EMBED_TEXTS_PER_MINUTE * 60)
        batch = missing[i : i + EMBED_BATCH]
        result = get_client().models.embed_content(
            model=EMBED_MODEL,
            contents=[t for _, t in batch],
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBED_DIM),
        )
        for (key, _), emb in zip(batch, result.embeddings, strict=True):
            cache[key] = emb.values
        if use_cache:
            _save_cache(cache, task_type)

    return [cache[k] for k in keys]


def get_collection(path: str = CHROMA_DIR) -> chromadb.Collection:
    client = chromadb.PersistentClient(path=path)
    # We supply our own Gemini vectors, so no Chroma embedding function is used.
    return client.get_or_create_collection(
        name=COLLECTION,
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )


def index_pdf(
    pdf_path: str | Path,
    collection: chromadb.Collection | None = None,
    *,
    source: str | None = None,
    owner: str = PUBLIC,
) -> int:
    """Chunk, embed and store one PDF. Re-running replaces that source's chunks."""
    collection = collection or get_collection()
    source = source or Path(pdf_path).stem
    chunks: list[Chunk] = chunk_pdf(pdf_path)
    if not chunks:
        raise ValueError("no text found in this PDF (is it a scanned image?)")
    collection.delete(where={"source": source})
    indexed_at = int(time.time())
    collection.add(
        ids=[f"{source}:{c.id}" for c in chunks],
        # Private uploads never touch the (committed) embeddings cache.
        embeddings=embed([c.text for c in chunks], "RETRIEVAL_DOCUMENT", use_cache=owner == PUBLIC),
        documents=[c.text for c in chunks],
        metadatas=[
            {
                "source": source,
                "clause_id": c.clause_id,
                "page": c.page,
                "owner": owner,
                "indexed_at": indexed_at,
            }
            for c in chunks
        ],
    )
    return len(chunks)


def index_private_upload(
    pdf_path: str | Path,
    display_name: str,
    owner: str,
    collection: chromadb.Collection | None = None,
) -> str:
    """Index a user's upload under an unguessable source name owned by their session."""
    if not owner or owner == PUBLIC:
        raise ValueError("a private upload needs a session owner id")
    stem = Path(display_name).stem[:60]
    source = f"{PRIVATE_PREFIX}{secrets.token_hex(8)}-{stem}"
    index_pdf(pdf_path, collection, source=source, owner=owner)
    return source


def source_label(source: str) -> str:
    """Human-readable name: strips the random token from private upload names."""
    if source.startswith(PRIVATE_PREFIX):
        return source[len(PRIVATE_PREFIX) :].split("-", 1)[-1]
    return source


def is_private(source: str) -> bool:
    return source.startswith(PRIVATE_PREFIX)


def search(
    query: str,
    k: int = 5,
    source: str | None = None,
    collection: chromadb.Collection | None = None,
) -> list[Hit]:
    collection = collection or get_collection()
    result = collection.query(
        query_embeddings=embed([query], "RETRIEVAL_QUERY"),
        n_results=k,
        where={"source": source} if source else None,
    )
    return [
        Hit(
            source=meta["source"],
            clause_id=meta["clause_id"],
            page=meta["page"],
            text=doc,
            distance=dist,
        )
        for doc, meta, dist in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0], strict=True
        )
    ]


def list_sources(
    owner: str | None = None, collection: chromadb.Collection | None = None
) -> list[str]:
    """Public sources, plus the private uploads of `owner` (a session id) if given."""
    collection = collection or get_collection()
    where = {"owner": PUBLIC} if owner is None else {"owner": {"$in": [PUBLIC, owner]}}
    metas = collection.get(where=where, include=["metadatas"])["metadatas"]
    return sorted({m["source"] for m in metas})


def can_access(
    source: str, owner: str | None, collection: chromadb.Collection | None = None
) -> bool:
    return source in list_sources(owner, collection)


def purge_expired_uploads(
    max_age_s: int = PRIVATE_TTL_S, collection: chromadb.Collection | None = None
) -> int:
    """Delete private uploads older than max_age_s. Returns the number of chunks removed."""
    collection = collection or get_collection()
    where = {
        "$and": [
            {"owner": {"$ne": PUBLIC}},
            {"indexed_at": {"$lt": int(time.time()) - max_age_s}},
        ]
    }
    ids = collection.get(where=where, include=[])["ids"]
    if ids:
        collection.delete(ids=ids)
    return len(ids)


def get_clause_text(
    source: str, clause_id: str, collection: chromadb.Collection | None = None
) -> str:
    """Full text of a clause (all its parts, in order), for showing citations."""
    collection = collection or get_collection()
    got = collection.get(
        where={"$and": [{"source": source}, {"clause_id": clause_id}]}, include=["documents"]
    )

    def part_number(chunk_id: str) -> int:  # "src:6.2.9#10" -> 10, so #10 sorts after #2
        return int(chunk_id.rsplit("#", 1)[1]) if "#" in chunk_id else 0

    parts = sorted(zip(got["ids"], got["documents"], strict=True), key=lambda p: part_number(p[0]))
    return "\n\n".join(doc for _, doc in parts)
