"""eval/runner.py — 골든셋 러너 (stdlib only).

서비스 의존성 0. search_fn/answer_fn 콜백만 받는다.
"""
from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field
from typing import Callable, Iterable, List, Optional

from eval.loader import GoldenItem


SearchFn = Callable[[str], List[int]]
AnswerFn = Callable[[str], str]


@dataclass
class RunResult:
    item_id: str
    question: str
    answer_text: str = ""
    retrieved_doc_ids: List[int] = field(default_factory=list)
    latency_ms: int = 0
    answer_match: bool = False
    retrieval_match: bool = False
    error: Optional[str] = None

    @property
    def passed(self) -> bool:
        if self.error is not None:
            return False
        return self.answer_match


def run_one(
    item: GoldenItem,
    search_fn: SearchFn,
    answer_fn: AnswerFn,
) -> RunResult:
    """단일 골든 항목 실행. 예외는 잡아서 error 필드에 기록."""
    started = time.perf_counter()
    try:
        retrieved = list(search_fn(item.question) or [])
        answer_text = str(answer_fn(item.question) or "")
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return RunResult(
            item_id=item.id,
            question=item.question,
            answer_text=answer_text,
            retrieved_doc_ids=retrieved,
            latency_ms=elapsed_ms,
            answer_match=_check_answer_match(answer_text, item.expected_answer_any),
            retrieval_match=_check_retrieval_match(retrieved, item.expected_doc_ids),
            error=None,
        )
    except Exception as e:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return RunResult(
            item_id=item.id,
            question=item.question,
            latency_ms=elapsed_ms,
            error=f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=2)}",
        )


def run_all(
    items: Iterable[GoldenItem],
    search_fn: SearchFn,
    answer_fn: AnswerFn,
    on_progress: Optional[Callable[[int, int, RunResult], None]] = None,
) -> List[RunResult]:
    items = list(items)
    out: List[RunResult] = []
    total = len(items)
    for i, item in enumerate(items, start=1):
        r = run_one(item, search_fn, answer_fn)
        out.append(r)
        if on_progress is not None:
            on_progress(i, total, r)
    return out


# ── 매칭 로직 ───────────────────────────────────────────────────────────────


def _normalize(s: str) -> str:
    return "".join(ch.lower() for ch in s if not ch.isspace())


def _check_answer_match(answer: str, expected_any: List[str]) -> bool:
    if not expected_any:
        return True  # 기대치 없으면 통과 처리
    a = _normalize(answer)
    for exp in expected_any:
        if _normalize(exp) and _normalize(exp) in a:
            return True
    return False


def _check_retrieval_match(retrieved: List[int], expected_any: List[int]) -> bool:
    if not expected_any:
        return True
    return bool(set(retrieved) & set(expected_any))
