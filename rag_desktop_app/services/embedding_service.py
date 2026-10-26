import threading
from typing import List
import numpy as np
from core.local_embedder import LocalEmbedder

_embedder = None
# 업로드 탭·USB 탭·검색이 동시에 불러도 모델 로드·인코딩은 한 번에 하나씩 (MPS 는 스레드 안전 보장 없음)
_lock = threading.Lock()


def _get_embedder() -> LocalEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = LocalEmbedder()
    return _embedder


def embed_chunks(texts: List[str]) -> np.ndarray:
    """청크 텍스트 리스트를 벡터 배열로 변환"""
    with _lock:
        return _get_embedder().encode(texts)


def embed_query(query: str) -> np.ndarray:
    """단일 질문 텍스트를 벡터로 변환"""
    with _lock:
        return _get_embedder().encode([query])[0]
