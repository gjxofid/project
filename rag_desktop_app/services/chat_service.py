"""Q&A 대화 저장/불러오기 — 이전 대화 목록에서 골라 이어서 묻는다.

Qt 비의존. 화면(gui/qa_widget.py)은 이 함수만 부른다.
"""
import re
from typing import List, Optional, Tuple

from database import SessionLocal
from models import ChatMessage, ChatSession
from services.rag_service import is_refusal

_TITLE_CHARS = 30
_HISTORY_PAIRS = 4          # RAG 맥락에 넣는 최근 답변 수 (qa_widget 과 같은 값)
_TITLE_TAILS = (("말해줘", "정리"), ("알려줘", "정리"), ("설명해줘", "정리"), ("보여줘", "정리"),
                ("정리해줘", "정리"), ("요약해줘", "요약"), ("찾아줘", "찾기"))


def make_title(question: str) -> str:
    """첫 질문을 목록에 보일 짧은 제목으로 — '어떤 파일에 있는 내용을 말해줘' → '어떤 파일 내용 정리'."""
    q = question.strip().rstrip("?!. ")
    for tail, noun in _TITLE_TAILS:
        if q.endswith(tail):
            q = q[: -len(tail)].rstrip() + " " + noun
            break
    q = re.sub(r"(에 있는|에서 나온|에 나온) ", " ", q)
    q = re.sub(r"(을|를) ", " ", q)
    q = re.sub(r"\s+", " ", q).strip()
    return q[:_TITLE_CHARS] or question.strip()[:_TITLE_CHARS]


def start_session(first_question: str) -> int:
    db = SessionLocal()
    try:
        row = ChatSession(title=make_title(first_question))
        db.add(row)
        db.commit()
        db.refresh(row)
        return row.id
    finally:
        db.close()


def add_message(session_id: int, role: str, text: str, sources: Optional[str] = None) -> None:
    db = SessionLocal()
    try:
        db.add(ChatMessage(session_id=session_id, role=role, text=text, sources=sources))
        db.commit()
    finally:
        db.close()


def delete_session(session_id: int) -> None:
    db = SessionLocal()
    try:
        db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
        db.query(ChatSession).filter(ChatSession.id == session_id).delete()
        db.commit()
    finally:
        db.close()


def list_sessions(limit: int = 50) -> List[dict]:
    """최근 대화부터 — [{id, title, created_at}]"""
    db = SessionLocal()
    try:
        rows = db.query(ChatSession).order_by(ChatSession.id.desc()).limit(limit).all()
        return [{"id": r.id, "title": r.title, "created_at": r.created_at} for r in rows]
    finally:
        db.close()


def get_messages(session_id: int) -> List[dict]:
    """대화 한 개의 말풍선들 — [{role, text, sources}] 순서대로"""
    db = SessionLocal()
    try:
        rows = (db.query(ChatMessage)
                .filter(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.id).all())
        return [{"role": r.role, "text": r.text, "sources": r.sources} for r in rows]
    finally:
        db.close()


def history_pairs(messages: List[dict]) -> List[Tuple[str, str]]:
    """대화 기록 → RAG 맥락용 [(질문, 답변)]. 거절 답변은 뺀다 (검색어가 엉뚱한 주제로 흐르지 않게)."""
    pairs, question = [], None
    for m in messages:
        if m["role"] == "me":
            question = m["text"]
        elif m["role"] == "ai" and question is not None:
            if not is_refusal(m["text"]):
                pairs.append((question, m["text"]))
            question = None
    return pairs[-_HISTORY_PAIRS:]
