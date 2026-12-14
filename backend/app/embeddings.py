"""Local, free text embeddings (Groq has no embeddings API).

fastembed runs all-MiniLM-L6-v2 with ONNX on the CPU: 384 dimensions, no torch,
no API key. The model (~90 MB) downloads once on first use.
"""
import asyncio
from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding

from .config import settings

DIMENSIONS = 384


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    # Keep the model next to the code (not /tmp, which a reboot clears).
    cache = Path(__file__).resolve().parents[1] / ".models"
    return TextEmbedding(settings.embedding_model, cache_dir=str(cache))


def embed_sync(texts: list[str]) -> list[list[float]]:
    return [[float(x) for x in vec] for vec in _model().embed(texts)]


async def embed_query(text: str) -> list[float]:
    # Embedding is CPU work; keep it off the event loop so live calls stay smooth.
    return (await asyncio.to_thread(embed_sync, [text]))[0]


def to_pgvector(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
