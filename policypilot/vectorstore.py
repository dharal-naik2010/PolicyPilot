"""Embed clause chunks with Gemini and store/search them in a local Chroma DB."""

import hashlib
import json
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


def embed(texts: list[str], task_type: str) -> list[list[float]]:
    """task_type is RETRIEVAL_DOCUMENT for chunks, RETRIEVAL_QUERY for questions.

    Cached on disk by text hash. Uncached texts are sent in batches, throttled so we
    stay under the free tier's per-minute limit (every text in a batch counts).
    """
    cache = _load_cache(task_type)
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


def index_pdf(pdf_path: str | Path, collection: chromadb.Collection | None = None) -> int:
    """Chunk, embed and upsert one PDF. Re-running replaces that document's chunks."""
    collection = collection or get_collection()
    source = Path(pdf_path).stem
    chunks: list[Chunk] = chunk_pdf(pdf_path)
    collection.delete(where={"source": source})
    collection.add(
        ids=[f"{source}:{c.id}" for c in chunks],
        embeddings=embed([c.text for c in chunks], "RETRIEVAL_DOCUMENT"),
        documents=[c.text for c in chunks],
        metadatas=[{"source": source, "clause_id": c.clause_id, "page": c.page} for c in chunks],
    )
    return len(chunks)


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


def list_sources(collection: chromadb.Collection | None = None) -> list[str]:
    collection = collection or get_collection()
    metas = collection.get(include=["metadatas"])["metadatas"]
    return sorted({m["source"] for m in metas})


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
