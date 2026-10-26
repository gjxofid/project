from typing import List
import numpy as np
from core.local_embedder import LocalEmbedder

_embedder = None


def _get_embedder() -> LocalEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = LocalEmbedder()
    return _embedder


def embed_chunks(texts: List[str]) -> np.ndarray:
    """청크 텍스트 리스트를 벡터 배열로 변환"""
    embedder = _get_embedder()
    return embedder.encode(texts)


def embed_query(query: str) -> np.ndarray:
    """단일 질문 텍스트를 벡터로 변환"""
    embedder = _get_embedder()
    return embedder.encode([query])[0]
