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
from config import (
    LLM_CONTEXT_BUDGET,
    RAG_CONTEXT_RESERVE,
    CHUNK_SIZE,
    TOP_K_DEFAULT,
)


def get_default_top_k() -> int:
    """
    PLAN_07: LLM 컨텍스트 예산 기반 동적 top_k.
    effective = LLM_CONTEXT_BUDGET - RAG_CONTEXT_RESERVE
    top_k    = effective // CHUNK_SIZE
    fallback = TOP_K_DEFAULT (보수적 하한)
    """
    if CHUNK_SIZE <= 0:
        return TOP_K_DEFAULT
    effective = max(0, LLM_CONTEXT_BUDGET - RAG_CONTEXT_RESERVE)
    dynamic = effective // CHUNK_SIZE
    return max(TOP_K_DEFAULT, dynamic)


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

        for doc in target_docs:
            # ── FAISS 검색 ──
            try:
                index = load_index(doc.id)
            except FileNotFoundError:
                continue

            k = min(search_k, index.ntotal)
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

            faiss_results = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx == -1:
                    continue
                chunk = chunk_map.get(idx)
                if chunk:
                    # IndexFlatIP: dist = 코사인 유사도 [-1, 1] → [0, 1]로 정규화
                    score = float((dist + 1) / 2)
                    result = ChunkResult(
                        chunk_id=chunk.id,
                        content=chunk.content,
                        page_num=chunk.page_num,
                        score=score,
                        document_id=doc.id,
                    )
                    faiss_results.append(result)
                    candidate_pool[chunk.id] = result

            for rank, r in enumerate(faiss_results, start=1):
                faiss_ranks[r.chunk_id] = rank

            # ── BM25 검색 ──
            if chunks:
                tokenized = [_korean_tokenize(c.content) for c in chunks]
                bm25 = BM25Okapi(tokenized)
                bm25_scores = bm25.get_scores(query_tokens)

                bm25_indexed = sorted(
                    enumerate(bm25_scores), key=lambda x: x[1], reverse=True
                )[:search_k]

                for rank, (idx, score) in enumerate(bm25_indexed, start=1):
                    if idx < len(chunks):
                        chunk = chunks[idx]
                        bm25_ranks[chunk.id] = rank
                        if chunk.id not in candidate_pool:
                            candidate_pool[chunk.id] = ChunkResult(
                                chunk_id=chunk.id,
                                content=chunk.content,
                                page_num=chunk.page_num,
                                score=float(score),
                                document_id=doc.id,
                            )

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
