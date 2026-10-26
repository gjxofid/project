"""PLAN_10 — eval.runner 단위 테스트.

# MOCK: search/answer 콜백은 사용자 정의 람다로 대체. ML 패키지 미의존.
"""
from __future__ import annotations

import time

from eval.loader import GoldenItem
from eval.runner import run_one, run_all


def _item(
    id="q1",
    question="질문",
    expected_answer_any=None,
    expected_doc_ids=None,
):
    return GoldenItem(
        id=id,
        question=question,
        expected_answer_any=expected_answer_any or [],
        expected_doc_ids=expected_doc_ids or [],
    )


# ── 정답 매칭 ───────────────────────────────────────────────────────────────


def test_run_one_answer_match_korean_substring():
    item = _item(expected_answer_any=["틸라코이드"])
    # MOCK: answer 함수가 정답 포함된 문장 반환
    r = run_one(item, lambda q: [1, 2], lambda q: "광합성의 명반응은 틸라코이드 막에서 일어난다.")
    assert r.answer_match is True
    assert r.error is None
    assert r.latency_ms >= 0


def test_run_one_answer_mismatch():
    item = _item(expected_answer_any=["틸라코이드"])
    r = run_one(item, lambda q: [1], lambda q: "스트로마에서 일어난다.")
    assert r.answer_match is False


def test_run_one_answer_match_case_insensitive_english():
    item = _item(expected_answer_any=["THYLAKOID"])
    r = run_one(item, lambda q: [1], lambda q: "It happens in the thylakoid membrane.")
    assert r.answer_match is True


def test_run_one_answer_match_whitespace_insensitive():
    item = _item(expected_answer_any=["IgG"])
    r = run_one(item, lambda q: [1], lambda q: "가장 풍부한 항체는 I g G 입니다.")
    # 공백 정규화 후 비교하므로 일치
    assert r.answer_match is True


def test_run_one_empty_expected_passes():
    item = _item(expected_answer_any=[])
    r = run_one(item, lambda q: [1], lambda q: "아무 답변")
    # 기대치 없으면 통과 처리
    assert r.answer_match is True


# ── 검색 매칭 ───────────────────────────────────────────────────────────────


def test_run_one_retrieval_match_intersection():
    item = _item(expected_doc_ids=[10, 20])
    r = run_one(item, lambda q: [5, 10, 99], lambda q: "x")
    assert r.retrieval_match is True


def test_run_one_retrieval_mismatch():
    item = _item(expected_doc_ids=[10, 20])
    r = run_one(item, lambda q: [1, 2, 3], lambda q: "x")
    assert r.retrieval_match is False


def test_run_one_retrieval_empty_expected_passes():
    item = _item(expected_doc_ids=[])
    r = run_one(item, lambda q: [99], lambda q: "x")
    assert r.retrieval_match is True


# ── 예외 처리 ───────────────────────────────────────────────────────────────


def test_run_one_search_exception_records_error():
    item = _item()
    def bad_search(q):
        raise RuntimeError("boom")
    r = run_one(item, bad_search, lambda q: "x")
    assert r.error is not None
    assert "RuntimeError" in r.error
    assert r.passed is False


def test_run_one_answer_exception_records_error():
    item = _item()
    def bad_answer(q):
        raise ValueError("nope")
    r = run_one(item, lambda q: [1], bad_answer)
    assert r.error is not None
    assert "ValueError" in r.error


# ── 다건 ─────────────────────────────────────────────────────────────────────


def test_run_all_calls_progress_callback():
    items = [_item(id=f"q{i}") for i in range(3)]
    seen = []
    def on_prog(i, total, r):
        seen.append((i, total, r.item_id))
    results = run_all(items, lambda q: [1], lambda q: "x", on_progress=on_prog)
    assert len(results) == 3
    assert seen == [(1, 3, "q0"), (2, 3, "q1"), (3, 3, "q2")]


def test_run_one_latency_measured():
    item = _item()
    def slow_answer(q):
        time.sleep(0.02)
        return "x"
    r = run_one(item, lambda q: [], slow_answer)
    assert r.latency_ms >= 15  # 20ms - 약간의 여유
