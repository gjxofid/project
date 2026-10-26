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


def test_answer_stream_without_chunks():
    tokens, result = _drain(rs.answer_stream("아무거나", []))
    assert tokens == [rs.NO_DOCS] and result.answer == rs.NO_DOCS and result.sources == []
