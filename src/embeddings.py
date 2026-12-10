"""Turn text into vectors with the OpenAI embedding model.

The API key is read from the .env file (OPENAI_API_KEY).
Run from the project root to check it:  python -m src.embeddings
"""
import os
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI

EMBEDDING_MODEL = "text-embedding-3-small"
BATCH_SIZE = 200  # how many texts to send in one request
CACHE_FILE = Path(__file__).resolve().parent.parent / "data" / "ticket_vectors.npy"

load_dotenv()
_client = None  # created on first use


def get_client() -> OpenAI:
    """Returns the OpenAI client, creating it the first time it is needed."""
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.environ["OPENAI_API_KEY"].strip())
    return _client


def embed(texts: list[str]) -> np.ndarray:
    """Take a list of texts.
    Returns one unit-length vector per text, as an array with one row per text."""
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        response = get_client().embeddings.create(model=EMBEDDING_MODEL, input=batch)
        vectors.extend(item.embedding for item in response.data)
    array = np.array(vectors, dtype=np.float32)
    return array / np.linalg.norm(array, axis=1, keepdims=True)


def embed_tickets(texts: list[str]) -> np.ndarray:
    """Take the text of every searchable ticket.
    Returns their vectors, read from the cache file when it matches, else freshly made."""
    if CACHE_FILE.exists():
        cached = np.load(CACHE_FILE)
        if len(cached) == len(texts):
            return cached
    vectors = embed(texts)
    np.save(CACHE_FILE, vectors)
    return vectors


if __name__ == "__main__":
    result = embed(["VPN keeps disconnecting", "Cannot stay connected to remote access"])
    print("Vectors:", result.shape)
    print("Similarity of the two sentences:", round(float(result[0] @ result[1]), 3))
