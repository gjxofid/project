"""
PLAN_08 — Counter-Question Engine 로깅 서비스

QueryDisambiguationLog 에 사용자의 해석 선택 이력을 기록.
실패 시 조용히 무시 (DB 오류로 RAG 흐름을 멈추지 않음).
"""
from __future__ import annotations

import json
from typing import List, Optional

from database import SessionLocal
from models import QueryDisambiguationLog


def log_choice(
    original_query: str,
    candidates: List[str],
    chosen_index: Optional[int],
    final_query: str,
) -> Optional[int]:
    """선택 이력 저장. 반환: 생성된 로그 id 또는 None(실패)."""
    try:
        db = SessionLocal()
        try:
            row = QueryDisambiguationLog(
                original_query=original_query,
                candidates_json=json.dumps(candidates, ensure_ascii=False),
                chosen_index=chosen_index,
                final_query=final_query,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return row.id
        finally:
            db.close()
    except Exception:
        return None
