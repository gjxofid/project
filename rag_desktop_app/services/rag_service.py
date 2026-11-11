"""
RAG 질의응답 서비스 — Chain-of-Thought 한국어 프롬프트

PLAN_07: LLM 컨텍스트 예산(LLM_CONTEXT_BUDGET - RAG_CONTEXT_RESERVE) 안에서
        검색 청크를 누적하다가 budget 초과 직전 cutoff 하여 입력 크기 보장.
"""
from typing import Generator, List, Tuple
from schemas import ChunkResult, AnswerSchema
from config import LLM_MAX_NEW_TOKENS, LLM_CONTEXT_BUDGET, RAG_CONTEXT_RESERVE

RAG_PROMPT = """당신은 한국어 문서 분석 전문가입니다.
반드시 한국어로만 답변하고, 아래 규칙을 엄격히 지키세요.

규칙:
1. 주어진 [문서 내용]에 근거한 내용만 답변하세요.
2. 문서에 없는 내용은 절대 추측하지 마세요. 문서에 없는 코드나 예시도 새로 만들지 마세요.
3. 확인할 수 없는 내용은 "제공된 문서에서 해당 내용을 찾을 수 없습니다."라고 답하세요.
4. 답변은 명확하고 간결하게 한국어로 작성하세요.
5. [이전 대화]가 있으면 질문이 무엇을 가리키는지 이해하는 데만 쓰고, 답의 근거는 [문서 내용]에서만 찾으세요.
6. 질문이 파일 이름이나 문서 전체 내용을 묻는 경우, [출처]의 파일 이름과 [문서 내용]을 바탕으로 정리해서 답하세요.

[문서 내용]
{context}
{history}
[질문]
{question}

[한국어 답변]"""

# 이어지는 질문의 신호 — 짧거나 이런 말로 시작하면 직전 질문을 붙여 검색한다
_FOLLOWUP_CUES = ("그럼", "그러면", "그건", "그거", "그게", "그것", "이건", "이거", "저건", "그 ", "이 ",
                  "또", "더 ", "왜", "예를", "예시", "자세히", "다른", "그리고")
_FOLLOWUP_MAX_CHARS = 20
_HISTORY_TURNS = 2          # 프롬프트에 넣는 최근 대화 수 (예산·속도)
_HISTORY_ANSWER_CHARS = 300  # 이전 답변은 앞부분만
_REFUSAL_MARK = "찾을 수 없습니다"


def is_refusal(answer: str) -> bool:
    """'찾을 수 없습니다' 류 답변인지. 거절 답변은 다음 질문의 맥락·검색어로 쓰지 않는다."""
    return _REFUSAL_MARK in answer


def build_search_query(question: str, history) -> str:
    """이어지는 질문이면 직전 질문을 붙여 검색 — '그럼 예방은?' 만으로는 문서를 못 찾는다.

    history: [(질문, 답변), ...] 오래된 것부터. 주제를 바꾼 긴 질문은 그대로 검색한다.
    """
    q = question.strip()
    if not history:
        return q
    if len(q) <= _FOLLOWUP_MAX_CHARS or q.startswith(_FOLLOWUP_CUES):
        return f"{history[-1][0]} {q}"
    return q


def _history_block(history) -> str:
    if not history:
        return ""
    lines = []
    for q, a in list(history)[-_HISTORY_TURNS:]:
        a = a.strip().replace("\n", " ")
        if is_refusal(a):  # 거절 답변은 빼야 다음 답이 거절 문장을 그대로 따라 하지 않는다
            lines.append(f"사용자: {q}")
            continue
        if len(a) > _HISTORY_ANSWER_CHARS:
            a = a[:_HISTORY_ANSWER_CHARS] + "…"
        lines.append(f"사용자: {q}\nAI: {a}")
    return "\n[이전 대화]\n" + "\n\n".join(lines) + "\n"


def _trim_to_budget(chunks: List[ChunkResult], budget_tokens: int) -> List[ChunkResult]:
    """
    임베더 토크나이저로 sub-token 카운트하여 budget 내로 청크 누적.
    토크나이저 로드 실패 시 문자 길이 휴리스틱 (1 sub-token ≈ 2 chars) 으로 fallback.
    """
    try:
        from core.chunker import _get_tokenizer
        tok = _get_tokenizer()
    except Exception:
        tok = None

    def _count(s: str) -> int:
        if tok is None:
            return max(1, len(s) // 2)
        try:
            return len(tok.encode(s, add_special_tokens=False))
        except Exception:
            return max(1, len(s) // 2)

    selected: List[ChunkResult] = []
    used = 0
    for c in chunks:
        cost = _count(c.content) + 16  # "[출처 N — 페이지 P]" 헤더 슬랙
        if used + cost > budget_tokens and selected:
            break
        selected.append(c)
        used += cost
    return selected or chunks[:1]


NO_DOCS = "관련 문서를 찾을 수 없습니다."


def _doc_names() -> dict:
    """문서 id → 파일명. 출처 머리말에 넣어야 모델이 '파일 이름이 뭐냐'에 답할 수 있다."""
    try:
        from services.document_service import get_all_documents
        return {d.id: d.filename for d in get_all_documents()}
    except Exception:
        return {}


def _build_prompt(question: str, chunks: List[ChunkResult], history=(),
                  names=None) -> Tuple[str, List[ChunkResult]]:
    """budget 안으로 청크를 자르고 프롬프트를 만든다 → (prompt, 실제 사용한 청크)."""
    # PLAN_07: LLM 컨텍스트 budget 안전망
    budget = max(0, LLM_CONTEXT_BUDGET - RAG_CONTEXT_RESERVE)
    chunks = _trim_to_budget(chunks, budget)
    names = names or {}
    context = "\n\n".join(
        f"[출처 {i+1} — {names.get(c.document_id, '문서')} · 페이지 {c.page_num}]\n{c.content}"
        for i, c in enumerate(chunks)
    )
    return RAG_PROMPT.format(context=context, question=question, history=_history_block(history)), chunks


def answer(question: str, chunks: List[ChunkResult]) -> AnswerSchema:
    """검색된 청크를 컨텍스트로 로컬 LLM에 주입해 한국어 답변 생성"""
    if not chunks:
        return AnswerSchema(answer=NO_DOCS, sources=[])
    prompt, chunks = _build_prompt(question, chunks, names=_doc_names())

    from core.local_llm import generate
    answer_text = generate(prompt, max_new_tokens=LLM_MAX_NEW_TOKENS)
    return AnswerSchema(answer=answer_text, sources=chunks)


def answer_stream(question: str, chunks: List[ChunkResult],
                  history=()) -> Generator[str, None, AnswerSchema]:
    """answer() 의 스트리밍판 — 토큰 조각을 yield 하고, 끝나면 AnswerSchema 를 return.

    summarize_stream 과 같은 방식: 호출자는 StopIteration.value 로 최종 결과를 받는다.
    history: 채팅의 최근 대화 [(질문, 답변), ...] — 이어지는 질문의 맥락.
    """
    if not chunks:
        yield NO_DOCS
        return AnswerSchema(answer=NO_DOCS, sources=[])
    prompt, chunks = _build_prompt(question, chunks, history, names=_doc_names())

    from core.local_llm import generate_stream
    text = ""
    for token in generate_stream(prompt, max_new_tokens=LLM_MAX_NEW_TOKENS):
        text += token
        yield token
    return AnswerSchema(answer=text.strip(), sources=chunks)
