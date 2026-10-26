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
2. 문서에 없는 내용은 절대 추측하지 마세요.
3. 확인할 수 없는 내용은 "제공된 문서에서 해당 내용을 찾을 수 없습니다."라고 답하세요.
4. 답변은 명확하고 간결하게 한국어로 작성하세요.

[문서 내용]
{context}

[질문]
{question}

[한국어 답변]"""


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


def _build_prompt(question: str, chunks: List[ChunkResult]) -> Tuple[str, List[ChunkResult]]:
    """budget 안으로 청크를 자르고 프롬프트를 만든다 → (prompt, 실제 사용한 청크)."""
    # PLAN_07: LLM 컨텍스트 budget 안전망
    budget = max(0, LLM_CONTEXT_BUDGET - RAG_CONTEXT_RESERVE)
    chunks = _trim_to_budget(chunks, budget)
    context = "\n\n".join(
        f"[출처 {i+1} — 페이지 {c.page_num}]\n{c.content}"
        for i, c in enumerate(chunks)
    )
    return RAG_PROMPT.format(context=context, question=question), chunks


def answer(question: str, chunks: List[ChunkResult]) -> AnswerSchema:
    """검색된 청크를 컨텍스트로 로컬 LLM에 주입해 한국어 답변 생성"""
    if not chunks:
        return AnswerSchema(answer=NO_DOCS, sources=[])
    prompt, chunks = _build_prompt(question, chunks)

    from core.local_llm import generate
    answer_text = generate(prompt, max_new_tokens=LLM_MAX_NEW_TOKENS)
    return AnswerSchema(answer=answer_text, sources=chunks)


def answer_stream(question: str, chunks: List[ChunkResult]) -> Generator[str, None, AnswerSchema]:
    """answer() 의 스트리밍판 — 토큰 조각을 yield 하고, 끝나면 AnswerSchema 를 return.

    summarize_stream 과 같은 방식: 호출자는 StopIteration.value 로 최종 결과를 받는다.
    """
    if not chunks:
        yield NO_DOCS
        return AnswerSchema(answer=NO_DOCS, sources=[])
    prompt, chunks = _build_prompt(question, chunks)

    from core.local_llm import generate_stream
    text = ""
    for token in generate_stream(prompt, max_new_tokens=LLM_MAX_NEW_TOKENS):
        text += token
        yield token
    return AnswerSchema(answer=text.strip(), sources=chunks)
