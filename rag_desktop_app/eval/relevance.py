"""eval/relevance.py — 정답 조각 표시 (stdlib only).

규칙: 기대 문장(expected_answer_any) 중 하나라도 들어 있는 조각 = 정답 조각.
     정답 여부는 골든셋을 만든 사람이 적은 기대 문장으로 자동 판단한다.
     사람이 확인하려면 report 로 나온 목록을 직접 읽는다.
"""
from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

from eval.loader import GoldenItem
from eval.runner import _normalize


def relevant_chunk_ids(item: GoldenItem, chunks: Iterable[Tuple[int, int, int, str]]) -> List[int]:
    """chunks: (chunk_id, doc_id, page_num, text) 목록 → 정답 조각 id 목록.

    기대 문서(expected_doc_ids) 안의 조각 중, 기대 문장을 담은 조각만 고른다.
    """
    keys = [_normalize(e) for e in item.expected_answer_any if _normalize(e)]
    docs = set(item.expected_doc_ids)
    out = []
    for chunk_id, doc_id, _page, text in chunks:
        if docs and doc_id not in docs:
            continue
        body = _normalize(text)
        if any(k in body for k in keys):
            out.append(chunk_id)
    return out


def chunk_prf(retrieved: Sequence[int], relevant: Sequence[int]) -> Tuple[float, float, float]:
    """조각 단위 정밀도·재현율·F1. 정답 조각이 없으면 0 으로 둔다."""
    if not retrieved or not relevant:
        return 0.0, 0.0, 0.0
    hit = len(set(retrieved) & set(relevant))
    p = hit / len(retrieved)
    r = hit / len(set(relevant))
    f = 0.0 if p + r == 0 else 2 * p * r / (p + r)
    return p, r, f
