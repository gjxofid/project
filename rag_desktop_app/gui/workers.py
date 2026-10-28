"""
QThread 워커 집합.

DocumentProcessWorker는 업로드 → 추출 → 청킹 → 임베딩 → 인덱싱의 5단계 파이프라인을
단일 스레드에서 순차적으로 실행하며, GUI에는 아래 시그널을 발행합니다.

  - progress(str)     : 사람이 읽는 상태 메시지 (기존 호환)
  - stage(str)        : 단계 키 ('prepare' | 'extract' | 'chunk' | 'embed' | 'index' | 'done')
  - percent(float)    : 전체 파이프라인 기준 진행률 (0.0 ~ 100.0)
  - finished(int)     : 완료된 문서 ID
  - error_occurred(str)

단계별 권장 진행률 구간 (animated_progress.STAGE_RANGES와 일치):
  prepare   0 →   3
  save      3 →   8        (문서 저장은 upload_widget에서 별도 처리)
  extract   8 →  22
  chunk    22 →  34
  embed    34 →  90        (배치 단위로 선형 보간)
  index    90 → 100
"""
from PySide6.QtCore import QThread, Signal
from typing import Optional, List


def _range_pct(stage: str, ratio: float = 1.0) -> float:
    """해당 단계 구간 안에서 ratio 위치의 절대 퍼센트(0~100)를 반환."""
    ranges = {
        "prepare": (0.0, 3.0),
        "save":    (3.0, 8.0),
        "extract": (8.0, 22.0),
        "chunk":   (22.0, 34.0),
        "embed":   (34.0, 90.0),
        "index":   (90.0, 100.0),
    }
    lo, hi = ranges.get(stage, (0.0, 100.0))
    r = max(0.0, min(1.0, float(ratio)))
    return lo + (hi - lo) * r


class DocumentProcessWorker(QThread):
    """문서 업로드 후 전체 파이프라인 비동기 실행 (추출→청킹→임베딩→인덱싱)"""
    progress = Signal(str)
    stage = Signal(str)          # 단계 키
    percent = Signal(float)      # 전체 진행률 (0.0~100.0)
    finished = Signal(int)
    error_occurred = Signal(str)

    def __init__(self, doc_id: int):
        super().__init__()
        self.doc_id = doc_id

    # ── 내부 헬퍼 ──
    def _emit_stage(self, stage_key: str, ratio: float, msg: str):
        self.stage.emit(stage_key)
        self.percent.emit(_range_pct(stage_key, ratio))
        self.progress.emit(msg)

    def run(self):
        try:
            from services.document_processor import extract_text, chunk_document
            from services.embedding_service import embed_chunks
            from services.index_service import build_index
            from services.document_service import update_status, update_chunk_count
            import numpy as np

            # 초기화
            self._emit_stage("prepare", 1.0, "파이프라인 시작…")

            # ① 텍스트 추출
            self._emit_stage("extract", 0.1, "텍스트 추출 중…")
            update_status(self.doc_id, "PROCESSING")
            pages = extract_text(self.doc_id)
            self._emit_stage("extract", 1.0, f"텍스트 추출 완료 ({len(pages)}페이지)")

            # ② 청킹
            self._emit_stage("chunk", 0.1, "문장 청킹 중…")
            chunks = chunk_document(self.doc_id, pages)
            if not chunks:
                # 빈 인덱스(차원 0)는 이후 모든 검색을 AssertionError 로 깨뜨린다
                raise ValueError("문서에서 글자를 찾지 못했어요 (스캔본 PDF는 지원하지 않아요)")
            update_chunk_count(self.doc_id, len(chunks))
            self._emit_stage("chunk", 1.0, f"청킹 완료 ({len(chunks)}개 청크)")

            # ③ 임베딩 — 배치 단위로 진행률 보고
            texts = [c.content for c in chunks]
            total = len(texts)
            BATCH = 32
            all_vectors = []

            self._emit_stage("embed", 0.0, f"임베딩 생성 중… (0/{total})")
            for start in range(0, total, BATCH):
                end = min(start + BATCH, total)
                batch_vectors = embed_chunks(texts[start:end])
                all_vectors.append(batch_vectors)
                ratio = end / float(total)
                self._emit_stage(
                    "embed", ratio, f"임베딩 생성 중… ({end}/{total})"
                )

            vectors = np.vstack(all_vectors)

            # ④ FAISS 인덱싱
            self._emit_stage("index", 0.1, "FAISS 인덱싱 중…")
            build_index(self.doc_id, vectors)
            self._emit_stage("index", 1.0, "인덱스 구축 완료")

            # 최종
            update_status(self.doc_id, "READY")
            from services.search_service import invalidate_bm25_cache
            invalidate_bm25_cache()
            self.stage.emit("done")
            self.percent.emit(100.0)
            self.progress.emit("✓ 처리 완료")
            self.finished.emit(self.doc_id)

        except Exception as e:
            import traceback
            traceback.print_exc()
            try:
                from services.document_service import update_status, set_error
                set_error(self.doc_id, str(e))
                update_status(self.doc_id, "FAILED")
            except Exception:
                pass
            self.error_occurred.emit(str(e))


class SearchWorker(QThread):
    results_ready = Signal(list)

    def __init__(
        self,
        query: str,
        doc_ids: Optional[List[int]] = None,  # None = 전체 검색
        top_k: int = 5,
    ):
        super().__init__()
        self.query = query
        self.doc_ids = doc_ids
        self.top_k = top_k

    def run(self):
        from services.search_service import search
        results = search(self.query, top_k=self.top_k, doc_ids=self.doc_ids)
        self.results_ready.emit(results)


class RAGWorker(QThread):
    token_received = Signal(str)   # 스트리밍: 답변 조각 (첫 글자가 바로 보이게)
    answer_ready = Signal(object)  # AnswerSchema
    error_occurred = Signal(str)

    def __init__(self, question: str, doc_ids: Optional[List[int]] = None, history=None):
        super().__init__()
        self.question = question
        self.doc_ids = doc_ids
        self.history = list(history or [])   # 채팅의 최근 대화 [(질문, 답변)]

    def run(self):
        try:
            from config import load_settings
            from services.search_service import search
            from services.rag_service import answer_stream, build_search_query

            # 설정 화면 슬라이더 값 — 질문마다 읽어 바로 반영
            query = build_search_query(self.question, self.history)
            chunks = search(query, top_k=load_settings()["rag_top_k"], doc_ids=self.doc_ids)
            gen = answer_stream(self.question, chunks, self.history)
            try:
                while True:
                    self.token_received.emit(next(gen))
            except StopIteration as e:
                self.answer_ready.emit(e.value)
        except Exception as e:
            self.error_occurred.emit(str(e))


class DisambiguateWorker(QThread):
    """PLAN_08 — 짧은 질문에 대해 LLM 1-pass 로 3개 해석 후보 생성.

    Signals:
        candidates_ready(list[str]) — 0~3개 후보 (빈 리스트면 원본 질문 그대로 진행)
        error_occurred(str)
    """
    candidates_ready = Signal(list)
    error_occurred   = Signal(str)

    def __init__(self, question: str):
        super().__init__()
        self.question = question

    def run(self):
        try:
            from core.disambiguator import propose
            cands = propose(self.question)
            self.candidates_ready.emit(cands)
        except Exception:
            # 반문 엔진은 실패해도 본 흐름을 멈추면 안 됨 — 빈 리스트로 신호
            self.candidates_ready.emit([])


class SummaryWorker(QThread):
    """
    스트리밍 요약 워커.

    Signals:
        token_received(str)  — 토큰이 생성될 때마다 발행 (UI 실시간 갱신용)
        summary_ready(object) — 생성 완료 시 SummarySchema 전달
        error_occurred(str)  — 오류 메시지
    """
    token_received = Signal(str)   # 스트리밍: 토큰 조각
    summary_ready  = Signal(object)  # SummarySchema (최종)
    error_occurred = Signal(str)

    def __init__(self, doc_id: int, force: bool = False):
        super().__init__()
        self.doc_id = doc_id
        self.force  = force   # True이면 캐시 무시하고 재생성

    def run(self):
        try:
            from services.summary_service import summarize_stream

            full_text = ""
            schema    = None
            gen = summarize_stream(self.doc_id, force=self.force)

            try:
                while True:
                    token = next(gen)
                    full_text += token
                    self.token_received.emit(token)
            except StopIteration as e:
                schema = e.value  # generator return value = SummarySchema

            if schema is None:
                # generator가 return 없이 끝난 경우 fallback
                from schemas import SummarySchema
                schema = SummarySchema(
                    summary_text=full_text.strip(),
                    chunk_count=0,
                    processing_time=0.0,
                )

            self.summary_ready.emit(schema)
        except Exception as e:
            self.error_occurred.emit(str(e))


class MailDraftWorker(QThread):
    """PLAN_15 — 메일 초안을 로컬 LLM 으로 다듬기.

    Signals:
        draft_ready(object)  : core.mail_composer.Draft
        failed(str)          : 사람이 읽는 실패 사유 (초안은 그대로 유지)
    """
    draft_ready = Signal(object)
    failed      = Signal(str)

    def __init__(self, draft, tone: str):
        super().__init__()
        self.draft = draft
        self.tone = tone

    def run(self):
        from core.mail_composer import build_ai_prompt, parse_ai_output
        try:
            from core.local_llm import generate
            raw = generate(build_ai_prompt(self.draft, self.tone), max_new_tokens=600)
        except ImportError:
            self.failed.emit("AI 모델 패키지가 설치되어 있지 않아요 — 템플릿 초안을 그대로 사용해요")
            return
        except Exception as e:
            self.failed.emit(f"AI 다듬기에 실패했어요: {e}")
            return
        new, reason = parse_ai_output(raw, self.draft)
        if new is None:
            self.failed.emit(reason)
        else:
            self.draft_ready.emit(new)
