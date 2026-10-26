"""
청킹 모듈 — 스마트 청킹 (kss) + 재귀 문자 분리 (langchain) 이중 전략

전략 선택:
  use_smart=True (기본)  → kss.split_sentences()로 한국어 문장 경계 인식 후 청킹
  kss 미설치 또는 실패 시 → langchain RecursiveCharacterTextSplitter fallback

kss 스마트 청킹 알고리즘:
  1. kss로 텍스트를 문장 단위로 분리
  2. 문장을 누적하다가 CHUNK_SIZE 토큰 초과 직전에 청크 확정
  3. 오버랩: 직전 청크의 마지막 N개 문장을 다음 청크 앞에 삽입
  → 문장 중간에서 잘리지 않아 컨텍스트 품질이 크게 향상됨
"""
from __future__ import annotations

from typing import List, Optional

from schemas import ChunkSchema
from config import CHUNK_SIZE, CHUNK_OVERLAP

# 한국어 재귀 분리 기준 (langchain fallback용)
_KO_SEPARATORS = [
    "\n\n",       # 문단 구분
    "\n",         # 줄바꿈
    "다. ",       # 한국어 문장 종결 어미
    "요. ",
    "죠. ",
    "임. ",
    "음. ",
    "함. ",
    "됩니다. ",
    "습니다. ",
    "입니다. ",
    ". ",         # 영문/일반 마침표
    "。",          # 일본어/중국어 마침표
    ", ",
    " ",
    "",
]

# kss 문장 분리 시 사용할 오버랩 문장 수
_KSS_OVERLAP_SENTENCES = 2
# 최소 토큰 수 (미달 시 앞 청크에 병합)
_MIN_TOKENS = 10


# ── 토큰 카운트 (임베더 토크나이저 기반 — PLAN_07) ─────────────────────────
# 임베더의 BPE/WordPiece 토크나이저로 정확히 측정.
# 최초 호출 시 1회 로드 후 캐시. 로드 실패 시 공백 split 로 fallback.
_TOKENIZER = None  # None=미시도, False=실패, 그 외=HF Tokenizer


def _get_tokenizer():
    global _TOKENIZER
    if _TOKENIZER is not None:
        return _TOKENIZER if _TOKENIZER is not False else None
    try:
        from transformers import AutoTokenizer
        from config import EMBEDDING_MODEL_NAME, MODELS_DIR, local_first
        _TOKENIZER = local_first(AutoTokenizer.from_pretrained, EMBEDDING_MODEL_NAME,
                                 cache_dir=str(MODELS_DIR))
        return _TOKENIZER
    except Exception:
        _TOKENIZER = False
        return None


def _tokenize_count(text: str) -> int:
    """임베더 sub-token 단위 토큰 수 (정확). 실패 시 공백 분리로 fallback."""
    tok = _get_tokenizer()
    if tok is None:
        return len(text.split())
    try:
        return len(tok.encode(text, add_special_tokens=False))
    except Exception:
        return len(text.split())


# ── kss 스마트 청킹 ──────────────────────────────────────────────────────────

def _split_smart(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    doc_id: int,
    page_num: Optional[int],
) -> List[ChunkSchema]:
    """
    kss 기반 한국어 문장 경계 청킹.
    - chunk_size: 목표 토큰 수 (초과 직전 청크 확정)
    - chunk_overlap: 이전 청크의 마지막 N 토큰 분량만큼 겹침
    """
    import kss

    # 1. 문장 분리 (safe=True → 예외 없이 fallback 처리)
    try:
        sentences: list[str] = kss.split_sentences(text, safe=True)
    except Exception:
        sentences = [s.strip() for s in text.split(". ") if s.strip()]

    if not sentences:
        return []

    raw_chunks: list[str] = []
    current: list[str] = []
    current_tokens: int = 0

    for sent in sentences:
        sent_tokens = _tokenize_count(sent)
        # 단일 문장이 이미 chunk_size를 초과하면 그냥 한 청크로 처리
        if sent_tokens >= chunk_size:
            if current:
                raw_chunks.append(" ".join(current))
                current = []
                current_tokens = 0
            # 표·슬라이드처럼 마침표 없는 페이지는 통째로 한 '문장' — 임베더가 앞 128토큰만 읽으므로 잘게 나눈다
            raw_chunks.extend(c.content for c in
                              _split_langchain(sent, chunk_size, chunk_overlap, doc_id, page_num))
            continue

        if current_tokens + sent_tokens > chunk_size and current:
            raw_chunks.append(" ".join(current))
            # 오버랩: 마지막 _KSS_OVERLAP_SENTENCES 문장을 다음 청크 앞에 포함
            overlap_sents = current[-_KSS_OVERLAP_SENTENCES:]
            current = overlap_sents[:]
            current_tokens = sum(_tokenize_count(s) for s in current)

        current.append(sent)
        current_tokens += sent_tokens

    if current:
        raw_chunks.append(" ".join(current))

    return _build_schemas(raw_chunks, doc_id, page_num)


# ── langchain fallback 청킹 ──────────────────────────────────────────────────

def _split_langchain(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    doc_id: int,
    page_num: Optional[int],
) -> List[ChunkSchema]:
    """langchain RecursiveCharacterTextSplitter 기반 청킹 (fallback)."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    # PLAN_07: 길이 함수를 sub-token 카운트로 설정 → chunk_size 단위가 sub-token 으로 통일
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=_KO_SEPARATORS,
        keep_separator=False,
        length_function=_tokenize_count,
    )
    raw_chunks = splitter.split_text(text)
    return _build_schemas(raw_chunks, doc_id, page_num)


# ── 공용 스키마 빌더 ─────────────────────────────────────────────────────────

def _build_schemas(
    raw_chunks: list[str],
    doc_id: int,
    page_num: Optional[int],
) -> List[ChunkSchema]:
    chunks: List[ChunkSchema] = []

    for idx, chunk_text in enumerate(raw_chunks):
        chunk_text = chunk_text.strip()
        token_count = _tokenize_count(chunk_text)

        # 너무 짧은 청크는 앞 청크에 병합
        if token_count < _MIN_TOKENS:
            if chunks:
                prev = chunks[-1]
                merged = prev.content + " " + chunk_text
                chunks[-1] = ChunkSchema(
                    id=None,
                    document_id=doc_id,
                    content=merged,
                    page_num=prev.page_num,
                    chunk_index=prev.chunk_index,
                    token_count=_tokenize_count(merged),
                )
                continue
            # 앞 청크 없으면 그냥 추가 (극단적으로 짧은 문서)

        chunks.append(ChunkSchema(
            id=None,
            document_id=doc_id,
            content=chunk_text,
            page_num=page_num,
            chunk_index=idx,
            token_count=token_count,
        ))

    return chunks


# ── 공개 Chunker 클래스 ──────────────────────────────────────────────────────

class Chunker:
    """
    청킹 인터페이스.
    use_smart=True (기본): kss 스마트 청킹 시도 → 실패 시 langchain fallback.
    use_smart=False: langchain 재귀 분리만 사용.
    """

    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        use_smart: bool = True,
    ):
        self.chunk_size    = chunk_size
        self.chunk_overlap = chunk_overlap
        self.use_smart     = use_smart
        self._kss_available: bool | None = None  # 첫 split() 호출 시 확인

    def _check_kss(self) -> bool:
        if self._kss_available is None:
            try:
                import kss  # noqa: F401
                self._kss_available = True
            except ImportError:
                self._kss_available = False
        return self._kss_available

    def split(
        self,
        text: str,
        page_num: Optional[int],
        doc_id: int,
    ) -> List[ChunkSchema]:
        """텍스트를 청크로 분리하여 ChunkSchema 리스트 반환."""
        if not text or not text.strip():
            return []

        if self.use_smart and self._check_kss():
            try:
                return _split_smart(
                    text, self.chunk_size, self.chunk_overlap, doc_id, page_num
                )
            except Exception:
                # kss 런타임 오류 시 langchain으로 fallback
                pass

        return _split_langchain(
            text, self.chunk_size, self.chunk_overlap, doc_id, page_num
        )
