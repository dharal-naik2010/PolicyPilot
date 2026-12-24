"""Single place for model names, paths and the Gemini client."""

import os
from functools import lru_cache

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

MODEL = os.getenv("POLICYPILOT_MODEL", "gemini-3.5-flash-lite")  # free tier: Flash is 20 req/day
EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 768
CHROMA_DIR = os.getenv("POLICYPILOT_CHROMA_DIR", ".chroma")
COLLECTION = "policies"
DEFAULT_SOURCE = os.getenv("POLICYPILOT_SOURCE", "ReAssure30_Policy_Wordings")
EMBED_CACHE = os.getenv("POLICYPILOT_EMBED_CACHE", "data/embeddings_cache.json")  # committed
QUERY_EMBED_CACHE = os.getenv("POLICYPILOT_QUERY_CACHE", ".cache/query_embeddings.json")
TEMPERATURE = 0.0


@lru_cache(maxsize=1)
def get_client() -> genai.Client:
    # Without retry_options google-genai makes a single attempt. With these, the SDK retries
    # 408/429/5xx with exponential backoff + jitter: 2s, 4s, 8s, 16s, 32s (~62s total), which
    # outlasts a free-tier per-minute quota window.
    return genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=6, initial_delay=2, max_delay=60)
        ),
    )
