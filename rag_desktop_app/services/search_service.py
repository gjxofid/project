"""
검색 서비스 — BM25 + FAISS 하이브리드 검색 (Reciprocal Rank Fusion)

BM25: 키워드 정확도 우수 (exact match)
FAISS: 의미적 유사도 우수 (semantic match)
RRF: 두 결과를 점수 합산하여 최적 Top-K 반환
"""
from typing import List, Optional, Dict, Sequence
import numpy as np

from database import SessionLocal
from models import Chunk, Document, DocumentStatus
from schemas import ChunkResult
from services.embedding_service import embed_query
from services.index_service import load_index

# BM25 캐시: frozenset(doc_id) → (all_chunks list, BM25Okapi object)
# 문서 추가·삭제·재처리 시 invalidate_bm25_cache() 로 비운다
_bm25_cache: dict = {}


def invalidate_bm25_cache() -> None:
    _bm25_cache.clear()


def _korean_tokenize(text: str) -> list[str]:
    """
    한국어에 최적화된 BM25 토크나이징.
    - 공백 분리 토큰 유지 (한국어 어절 단위)
    - 추가로 2-gram 문자 n-gram 생성 → 조사/어미 변형에도 매칭 가능
    - 영숫자는 소문자 변환 후 추가
    """
    import re
    tokens = []
    # 1) 공백 분리 어절
    words = text.split()
    for w in words:
        w_clean = re.sub(r"[^\w]", "", w)
        if w_clean:
            tokens.append(w_clean.lower())
    # 2) 2-gram (한글 문자 단위) — 어미/조사 변형 대응
    text_only = re.sub(r"[^\uAC00-\uD7A3]", "", text)  # 한글만 추출
    for i in range(len(text_only) - 1):
        tokens.append(text_only[i:i+2])
    return tokens if tokens else text.split()


def _index_usable(index, query_vector) -> bool:
    """색인과 질문 벡터의 차원이 같고 비어 있지 않아야 검색할 수 있다.

    설정에서 임베딩 모델을 바꾸면 기존 문서 색인(예: 384차원)과 새 질문 벡터의 차원이 달라져
    faiss 가 AssertionError 로 전체 검색을 멈춘다 — 그런 문서는 '다시 처리' 전까지 건너뛴다.
    """
    return index.ntotal > 0 and index.d == query_vector.shape[1]


def search(
    query: str,
    doc_id: Optional[int] = None,           # 단일 문서 필터 (하위 호환)
    top_k: int = 5,
    use_hybrid: bool = True,
    doc_ids: Optional[Sequence[int]] = None, # 복수 문서 필터 (우선 적용)
) -> List[ChunkResult]:
    """
    BM25 + FAISS 하이브리드 검색.
    - doc_ids 가 지정되면 해당 문서들 내에서만 검색.
    - doc_id  는 단일 문서 필터 (하위 호환 유지).
    - 둘 다 None이면 전체 READY 문서에서 검색.
    use_hybrid=False 이면 FAISS 단독 검색 (fallback).
    """
    # doc_ids 우선, 없으면 doc_id 단일 값으로 변환
    effective_ids: Optional[List[int]] = None
    if doc_ids is not None and len(doc_ids) > 0:
        effective_ids = list(doc_ids)
    elif doc_id is not None:
        effective_ids = [doc_id]

    if use_hybrid:
        try:
            return _hybrid_search(query, effective_ids, top_k)
        except ImportError:
            pass  # rank-bm25 미설치 시 FAISS 단독으로 fallback
    return _faiss_search(query, effective_ids, top_k)


def _faiss_search(
    query: str,
    doc_ids: Optional[List[int]],
    top_k: int,
) -> List[ChunkResult]:
    """FAISS 벡터 검색 단독"""
    query_vector = embed_query(query).reshape(1, -1).astype(np.float32)

    db = SessionLocal()
    try:
        q = db.query(Document).filter(Document.status == DocumentStatus.READY)
        if doc_ids:
            q = q.filter(Document.id.in_(doc_ids))
        target_docs = q.all()

        if not target_docs:
            return []

        all_results: List[ChunkResult] = []

        for doc in target_docs:
            try:
                index = load_index(doc.id)
            except FileNotFoundError:
                continue
            if not _index_usable(index, query_vector):
                continue

            k = min(top_k, index.ntotal)
            distances, indices = index.search(query_vector, k)

            chunks = (
                db.query(Chunk)
                .filter(Chunk.document_id == doc.id)
                .order_by(Chunk.chunk_index)
                .all()
            )
            chunk_map = {
                (c.vector_index if c.vector_index is not None else c.chunk_index): c
                for c in chunks
            }

            for dist, idx in zip(distances[0], indices[0]):
                if idx == -1:
                    continue
                chunk = chunk_map.get(idx)
                if chunk:
                    # IndexFlatIP: dist = 코사인 유사도 [-1, 1] → [0, 1]로 정규화
                    score = float((dist + 1) / 2)
                    all_results.append(ChunkResult(
                        chunk_id=chunk.id,
                        content=chunk.content,
                        page_num=chunk.page_num,
                        score=score,
                        document_id=doc.id,
                    ))

        all_results.sort(key=lambda r: r.score, reverse=True)
        return all_results[:top_k]
    finally:
        db.close()


def _hybrid_search(
    query: str,
    doc_ids: Optional[List[int]],
    top_k: int,
    bm25_weight: float = 0.3,
    faiss_weight: float = 0.7,
) -> List[ChunkResult]:
    """BM25 + FAISS RRF(Reciprocal Rank Fusion) 하이브리드 검색"""
    from rank_bm25 import BM25Okapi

    query_vector = embed_query(query).reshape(1, -1).astype(np.float32)
    query_tokens = _korean_tokenize(query)

    db = SessionLocal()
    try:
        q = db.query(Document).filter(Document.status == DocumentStatus.READY)
        if doc_ids:
            q = q.filter(Document.id.in_(doc_ids))
        target_docs = q.all()

        if not target_docs:
            return []

        candidate_pool: Dict[int, ChunkResult] = {}  # chunk_id → ChunkResult
        faiss_ranks: Dict[int, int] = {}   # chunk_id → rank (1-based)
        bm25_ranks: Dict[int, int] = {}

        search_k = min(top_k * 4, 40)  # 넉넉하게 후보 수집

        # 순위는 문서를 가로질러 한 번에 매긴다 — 문서마다 1등을 주면
        # 관련 없는 문서의 1등이 관련 있는 문서의 2등을 밀어낸다.
        faiss_hits: List[ChunkResult] = []
        all_chunks: list = []   # (Chunk, doc_id) — BM25 를 전체 청크로 한 번만 만든다

        for doc in target_docs:
            # ── FAISS 검색 ──
            try:
                index = load_index(doc.id)
            except FileNotFoundError:
                continue
            if not _index_usable(index, query_vector):
                continue

            k = min(search_k, index.ntotal)
            distances, indices = index.search(query_vector, k)

            chunks = (
                db.query(Chunk)
                .filter(Chunk.document_id == doc.id)
                .order_by(Chunk.chunk_index)
                .all()
            )
            all_chunks.extend((c, doc.id) for c in chunks)
            chunk_map = {
                (c.vector_index if c.vector_index is not None else c.chunk_index): c
                for c in chunks
            }

            for dist, idx in zip(distances[0], indices[0]):
                if idx == -1:
                    continue
                chunk = chunk_map.get(idx)
                if chunk:
                    # IndexFlatIP: dist = 코사인 유사도 [-1, 1] → [0, 1]로 정규화
                    faiss_hits.append(ChunkResult(
                        chunk_id=chunk.id,
                        content=chunk.content,
                        page_num=chunk.page_num,
                        score=float((dist + 1) / 2),
                        document_id=doc.id,
                    ))

        faiss_hits.sort(key=lambda r: r.score, reverse=True)
        for rank, r in enumerate(faiss_hits[:search_k], start=1):
            faiss_ranks[r.chunk_id] = rank
            candidate_pool[r.chunk_id] = r

        # ── BM25 검색 (캐시: 문서 집합이 같으면 재구성 생략) ──
        if all_chunks:
            cache_key = frozenset(doc.id for doc in target_docs)
            cached = _bm25_cache.get(cache_key)
            if cached is None:
                bm25 = BM25Okapi([_korean_tokenize(c.content) for c, _ in all_chunks])
                _bm25_cache[cache_key] = (all_chunks, bm25)
            else:
                all_chunks, bm25 = cached  # 캐시 hit: DB 청크 재조회 결과 대신 캐시 사용
            bm25_scores = bm25.get_scores(query_tokens)
            bm25_indexed = sorted(
                enumerate(bm25_scores), key=lambda x: x[1], reverse=True
            )[:search_k]

            for rank, (idx, score) in enumerate(bm25_indexed, start=1):
                chunk, doc_id = all_chunks[idx]
                bm25_ranks[chunk.id] = rank
                candidate_pool.setdefault(chunk.id, ChunkResult(
                    chunk_id=chunk.id,
                    content=chunk.content,
                    page_num=chunk.page_num,
                    score=float(score),
                    document_id=doc_id,
                ))

        # ── RRF 점수 계산 ──
        K = 60  # RRF 표준 상수
        rrf_scores: Dict[int, float] = {}

        for chunk_id in candidate_pool:
            faiss_rrf = faiss_weight / (K + faiss_ranks.get(chunk_id, 9999))
            bm25_rrf  = bm25_weight  / (K + bm25_ranks.get(chunk_id, 9999))
            rrf_scores[chunk_id] = faiss_rrf + bm25_rrf

        sorted_ids = sorted(rrf_scores, key=rrf_scores.__getitem__, reverse=True)[:top_k]

        final = []
        for cid in sorted_ids:
            r = candidate_pool[cid]
            r.score = rrf_scores[cid]
            final.append(r)

        return final
    finally:
        db.close()
