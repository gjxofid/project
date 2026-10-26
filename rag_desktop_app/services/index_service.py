from pathlib import Path
from typing import Dict
import numpy as np
import faiss
from config import INDEXES_DIR


_index_cache: Dict[int, faiss.Index] = {}


def build_index(doc_id: int, vectors: np.ndarray) -> str:
    """벡터 배열로 FAISS 인덱스를 빌드하고 파일로 저장.

    임베딩 모델이 normalize_embeddings=True로 L2 정규화된 벡터를 생성하므로
    IndexFlatIP(내적)를 사용 — 정규화 벡터에서 내적 = 코사인 유사도.
    IndexFlatL2 대비 동일한 결과이지만 의미적으로 올바르고 검색 속도가 빠름.
    """
    vectors = vectors.astype(np.float32)
    dim = vectors.shape[1]
    index = faiss.IndexFlatIP(dim)  # Inner Product == Cosine Similarity (정규화 벡터)
    index.add(vectors)

    index_path = _index_path(doc_id)
    faiss.write_index(index, str(index_path))
    _index_cache[doc_id] = index
    return str(index_path)


def load_index(doc_id: int) -> faiss.Index:
    """캐시 또는 파일에서 FAISS 인덱스를 로드"""
    if doc_id in _index_cache:
        return _index_cache[doc_id]

    path = _index_path(doc_id)
    if not path.exists():
        raise FileNotFoundError(f"인덱스 파일 없음: {path}")

    index = faiss.read_index(str(path))
    _index_cache[doc_id] = index
    return index


def load_all_indexes():
    """프로그램 시작 시 모든 기존 인덱스 자동 로드"""
    for faiss_file in INDEXES_DIR.glob("*.faiss"):
        doc_id = int(faiss_file.stem)
        try:
            load_index(doc_id)
        except Exception:
            pass


def _index_path(doc_id: int) -> Path:
    return INDEXES_DIR / f"{doc_id}.faiss"
