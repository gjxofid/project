"""RAG 답변 스트리밍 테스트 (LLM 없이 generate_stream 을 대체)."""
import sys
import types

from schemas import ChunkResult
import services.rag_service as rs


def _drain(gen):
    tokens = []
    try:
        while True:
            tokens.append(next(gen))
    except StopIteration as e:
        return tokens, e.value


def test_answer_stream_yields_tokens_then_schema(monkeypatch):
    fake = types.ModuleType("core.local_llm")
    fake.generate_stream = lambda prompt, max_new_tokens=0: iter(["교착 ", "상태는 ", "네 조건"])
    monkeypatch.setitem(sys.modules, "core.local_llm", fake)
    chunk = ChunkResult(chunk_id=1, content="교착 상태 조건", page_num=3, score=0.9, document_id=1)

    tokens, result = _drain(rs.answer_stream("교착 상태?", [chunk]))

    assert tokens == ["교착 ", "상태는 ", "네 조건"]
    assert result.answer == "교착 상태는 네 조건"
    assert result.sources == [chunk]


HISTORY = [("교착 상태가 생기는 조건이 뭐야?", "상호 배제, 점유와 대기, 비선점, 순환 대기입니다.")]


def test_followup_question_searches_with_previous_question():
    """'그럼 예방은?' 만으로는 문서를 못 찾는다 — 직전 질문을 붙여 검색한다."""
    assert rs.build_search_query("그럼 예방은 어떻게 해?", HISTORY) == \
        "교착 상태가 생기는 조건이 뭐야? 그럼 예방은 어떻게 해?"
    assert rs.build_search_query("왜?", HISTORY).endswith(" 왜?")


def test_new_topic_or_first_question_is_searched_as_is():
    long_new_topic = "광합성의 명반응은 엽록체의 어느 부분에서 일어나는지 설명해줘"
    assert rs.build_search_query(long_new_topic, HISTORY) == long_new_topic
    assert rs.build_search_query("그럼 예방은?", []) == "그럼 예방은?"


def test_prompt_includes_recent_history_only():
    chunk = ChunkResult(chunk_id=1, content="예방: 자원 순서를 정한다", page_num=3, score=1, document_id=1)
    history = [("첫 질문", "첫 답")] + HISTORY + [("둘째 질문", "가" * 500)]
    prompt, _ = rs._build_prompt("그럼 예방은?", [chunk], history)
    assert "사용자: 둘째 질문" in prompt and "사용자: 교착 상태가 생기는" in prompt
    assert "첫 질문" not in prompt                       # 최근 2턴만
    assert "가" * 301 not in prompt                       # 긴 답은 앞부분만
    no_history, _ = rs._build_prompt("질문", [chunk])
    assert "사용자:" not in no_history                   # 대화가 없으면 블록도 없음


def test_source_header_names_the_file_and_page():
    """모델이 '파일 이름이 뭐냐'에 답하려면 출처 머리말에 파일명이 있어야 한다."""
    chunk = ChunkResult(chunk_id=1, content="내용", page_num=7, score=1, document_id=2)
    prompt, _ = rs._build_prompt("이 파일 내용 정리해줘", [chunk], names={2: "발표자료.pdf"})
    assert "[출처 1 — 발표자료.pdf · 페이지 7]" in prompt


def test_refusal_answer_is_left_out_of_history():
    """거절 답변이 다음 프롬프트에 들어가면 모델이 거절 문장을 그대로 따라 한다."""
    chunk = ChunkResult(chunk_id=1, content="pivot 코드", page_num=13, score=1, document_id=1)
    history = [("pivot 코드 찾아줘", "제공된 문서에서 해당 내용을 찾을 수 없습니다.")]
    prompt, _ = rs._build_prompt("13페이지에 있는데?", [chunk], history)
    assert "사용자: pivot 코드 찾아줘" in prompt
    assert "찾을 수 없습니다" not in prompt.split("[이전 대화]")[-1].split("[질문]")[0]


def test_answer_stream_passes_history_to_prompt(monkeypatch):
    seen = {}
    fake = types.ModuleType("core.local_llm")

    def gen(prompt, max_new_tokens=0):
        seen["prompt"] = prompt
        return iter(["답"])

    fake.generate_stream = gen
    monkeypatch.setitem(sys.modules, "core.local_llm", fake)
    chunk = ChunkResult(chunk_id=1, content="내용", page_num=1, score=1, document_id=1)
    _drain(rs.answer_stream("그럼 예방은?", [chunk], HISTORY))
    assert "교착 상태가 생기는 조건이 뭐야?" in seen["prompt"]


def test_answer_stream_without_chunks():
    tokens, result = _drain(rs.answer_stream("아무거나", []))
    assert tokens == [rs.NO_DOCS] and result.answer == rs.NO_DOCS and result.sources == []
