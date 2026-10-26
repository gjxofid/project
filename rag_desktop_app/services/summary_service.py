"""
문서 요약 서비스 — 속도 최적화 버전

최적화 내용:
  1. DB 캐싱   — 동일 문서는 재생성 없이 즉시 반환
  2. 스마트 청크 선택 — 앞·중간·끝 균등 5개로 입력 압축 (8→5)
  3. 그리디 디코딩 — do_sample=False 로 15~25% 속도 향상
  4. max_new_tokens 350 — 구조화 요약에 충분한 길이
  5. 스트리밍  — summarize_stream() 으로 토큰 단위 yield 지원
"""
import time
from typing import Generator, Optional

from database import SessionLocal
from models import Chunk, SummaryCache
from schemas import SummarySchema

# ── 설정 ──────────────────────────────────────────────────────────────────────

SUMMARY_CHUNK_LIMIT = 5          # 입력 청크 수 (8→5, 약 40% 입력 감소)
MAX_NEW_TOKENS      = 350        # 구조화 요약에 충분한 출력 길이
CACHE_ENABLED       = True       # False로 설정 시 캐시 무시하고 항상 재생성

SUMMARY_PROMPT = """당신은 한국어 문서 요약 전문가입니다.
다음 문서를 한국어로 체계적으로 요약해주세요. 반드시 한국어로만 작성하세요.

[문서 내용]
{text}

[요약 형식]
**핵심 주제**: (1~2문장으로 핵심 주제 서술)

**주요 내용**:
1.
2.
3.

**결론**: (핵심 시사점이나 결론을 1~2문장으로)

[한국어 요약]"""


# ── 청크 선택 ─────────────────────────────────────────────────────────────────

def _select_chunks(chunks: list) -> list:
    """
    앞·중간·끝 균등 분포로 SUMMARY_CHUNK_LIMIT개 선택.
    - 문서 전체 흐름을 고르게 반영
    - 단순 앞 N개 대비 결론 섹션 포함 가능
    """
    n = len(chunks)
    if n <= SUMMARY_CHUNK_LIMIT:
        return chunks

    # 균등 간격 인덱스 (첫·끝 반드시 포함)
    import math
    step = (n - 1) / (SUMMARY_CHUNK_LIMIT - 1)
    indices = sorted({round(i * step) for i in range(SUMMARY_CHUNK_LIMIT)})
    return [chunks[i] for i in indices]


# ── 캐시 헬퍼 ─────────────────────────────────────────────────────────────────

def _get_cache(doc_id: int, db) -> Optional[SummaryCache]:
    return db.query(SummaryCache).filter(SummaryCache.document_id == doc_id).first()


def _save_cache(doc_id: int, schema: SummarySchema, db) -> None:
    row = db.query(SummaryCache).filter(SummaryCache.document_id == doc_id).first()
    if row:
        row.summary_text    = schema.summary_text
        row.chunk_count     = schema.chunk_count
        row.processing_time = int(schema.processing_time)
    else:
        row = SummaryCache(
            document_id     = doc_id,
            summary_text    = schema.summary_text,
            chunk_count     = schema.chunk_count,
            processing_time = int(schema.processing_time),
        )
        db.add(row)
    db.commit()


# ── 공용 청크 로더 ────────────────────────────────────────────────────────────

def _load_chunks(doc_id: int, db) -> list:
    return (
        db.query(Chunk)
        .filter(Chunk.document_id == doc_id)
        .order_by(Chunk.chunk_index)
        .all()
    )


def _build_prompt(chunks: list) -> tuple[str, int]:
    """프롬프트 생성 → (prompt, 선택 청크 수)"""
    selected = _select_chunks(chunks)
    combined = "\n\n".join(
        f"[섹션 {i+1}]\n{chunk.content}"
        for i, chunk in enumerate(selected)
    )
    return SUMMARY_PROMPT.format(text=combined), len(selected)


# ── 비스트리밍 요약 ──────────────────────────────────────────────────────────

def summarize(doc_id: int, force: bool = False) -> SummarySchema:
    """
    청크들을 합쳐 LLM 1회 호출로 구조화 요약.

    Args:
        doc_id: 문서 ID
        force:  True 이면 캐시 무시하고 항상 재생성
    """
    from core.local_llm import generate

    db = SessionLocal()
    try:
        # ── 캐시 확인 ──
        if CACHE_ENABLED and not force:
            cached = _get_cache(doc_id, db)
            if cached:
                return SummarySchema(
                    summary_text    = cached.summary_text,
                    chunk_count     = cached.chunk_count,
                    processing_time = float(cached.processing_time),
                )

        # ── 생성 ──
        chunks = _load_chunks(doc_id, db)
        if not chunks:
            return SummarySchema(summary_text="청크 없음", chunk_count=0, processing_time=0.0)

        prompt, n_chunks = _build_prompt(chunks)
        start = time.time()
        summary_text = generate(prompt, max_new_tokens=MAX_NEW_TOKENS)
        elapsed = time.time() - start

        result = SummarySchema(
            summary_text    = summary_text,
            chunk_count     = n_chunks,
            processing_time = elapsed,
        )

        # ── 캐시 저장 ──
        if CACHE_ENABLED:
            try:
                _save_cache(doc_id, result, db)
            except Exception:
                pass  # 캐시 저장 실패해도 결과는 반환

        return result
    finally:
        db.close()


# ── 스트리밍 요약 ────────────────────────────────────────────────────────────

def summarize_stream(
    doc_id: int,
    force: bool = False,
) -> Generator[str, None, SummarySchema]:
    """
    토큰 단위 스트리밍 요약 generator.

    사용법 (QThread 내):
        gen = summarize_stream(doc_id)
        full_text = ""
        for token in gen:
            full_text += token
            emit token_received signal
        schema = gen.value   # StopIteration 후 SummarySchema

    Yields:
        str: 생성된 토큰 조각
    Returns (via StopIteration.value):
        SummarySchema with full summary_text and timing
    """
    from core.local_llm import generate_stream

    db = SessionLocal()
    try:
        # ── 캐시 확인 ──
        if CACHE_ENABLED and not force:
            cached = _get_cache(doc_id, db)
            if cached:
                # 캐시 히트: 전체 텍스트를 한 번에 yield (스트리밍처럼 보이게)
                schema = SummarySchema(
                    summary_text    = cached.summary_text,
                    chunk_count     = cached.chunk_count,
                    processing_time = float(cached.processing_time),
                )
                yield cached.summary_text
                return schema

        chunks = _load_chunks(doc_id, db)
        if not chunks:
            yield "청크 없음"
            return SummarySchema(summary_text="청크 없음", chunk_count=0, processing_time=0.0)

        prompt, n_chunks = _build_prompt(chunks)
        start = time.time()
        full_text = ""

        for token in generate_stream(prompt, max_new_tokens=MAX_NEW_TOKENS):
            full_text += token
            yield token

        elapsed = time.time() - start
        result = SummarySchema(
            summary_text    = full_text.strip(),
            chunk_count     = n_chunks,
            processing_time = elapsed,
        )

        if CACHE_ENABLED:
            try:
                _save_cache(doc_id, result, db)
            except Exception:
                pass

        return result
    finally:
        db.close()


def invalidate_cache(doc_id: int) -> None:
    """문서 재처리 등으로 캐시 무효화가 필요할 때 호출"""
    db = SessionLocal()
    try:
        db.query(SummaryCache).filter(SummaryCache.document_id == doc_id).delete()
        db.commit()
    finally:
        db.close()
