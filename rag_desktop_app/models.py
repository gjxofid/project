from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Date, Enum, ForeignKey, func
)
import enum
from database import Base


class DocumentStatus(str, enum.Enum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    READY = "READY"
    FAILED = "FAILED"


class FileType(str, enum.Enum):
    PDF = "PDF"
    DOCX = "DOCX"


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), nullable=False)
    file_type = Column(Enum(FileType), nullable=False)
    file_size = Column(Integer, nullable=False)
    status = Column(Enum(DocumentStatus), nullable=False, default=DocumentStatus.UPLOADED)
    chunk_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=func.now())


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    content = Column(Text, nullable=False)
    page_num = Column(Integer, nullable=True)
    chunk_index = Column(Integer, nullable=False)
    token_count = Column(Integer, nullable=False)
    vector_index = Column(Integer, nullable=True)


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    color = Column(String(7), default="#888888")  # #RRGGBB 형식
    created_at = Column(DateTime, default=func.now())


class DocumentCategory(Base):
    __tablename__ = "document_categories"

    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True)


class SummaryCache(Base):
    """문서 요약 캐시 — 동일 문서 재요약 시 즉시 반환"""
    __tablename__ = "summary_cache"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, unique=True)
    summary_text = Column(Text, nullable=False)
    chunk_count  = Column(Integer, nullable=False, default=0)
    processing_time = Column(Integer, nullable=False, default=0)  # 초 단위 (int)
    created_at  = Column(DateTime, default=func.now())
    updated_at  = Column(DateTime, default=func.now(), onupdate=func.now())


class Contact(Base):
    """PLAN_14 — 주요 연락처. 이름 필수, 메일·전화번호 중 하나 이상."""
    __tablename__ = "contacts"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    name       = Column(String(100), nullable=False)
    email      = Column(String(255), nullable=True)
    phone      = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=func.now())


class FollowUpStatus(str, enum.Enum):
    WAITING     = "WAITING"
    IN_PROGRESS = "IN_PROGRESS"
    DONE        = "DONE"


class FollowUp(Base):
    """PLAN_15 M3 — 회신 대기 업무 상태."""
    __tablename__ = "followups"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    contact_id = Column(Integer, ForeignKey("contacts.id", ondelete="CASCADE"), nullable=True)
    to_email   = Column(String(255), nullable=False)
    subject    = Column(String(500), nullable=False)
    situation  = Column(String(50), nullable=False)
    status     = Column(Enum(FollowUpStatus), nullable=False, default=FollowUpStatus.WAITING)
    due_date   = Column(Date, nullable=False)
    created_at = Column(DateTime, default=func.now())
    done_at    = Column(DateTime, nullable=True)


class QueryDisambiguationLog(Base):
    """PLAN_08 — Counter-Question Engine 선택 이력.

    동일/유사 질문이 다시 들어왔을 때 과거 선택을 우선 정렬에 활용.
    chosen_index=None 은 "원본 그대로" 옵션을 의미.
    """
    __tablename__ = "query_disambiguation_logs"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    created_at      = Column(DateTime, default=func.now())
    original_query  = Column(Text, nullable=False)
    candidates_json = Column(Text, nullable=False)   # JSON string list
    chosen_index    = Column(Integer, nullable=True) # NULL = 원본 그대로
    final_query     = Column(Text, nullable=False)


class ChatSession(Base):
    """Q&A 대화 한 개. 목록에서 골라 이어서 묻는다."""
    __tablename__ = "chat_sessions"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    title      = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=func.now())


class ChatMessage(Base):
    """대화 한 줄. role = me | ai. sources 는 '출처 · 파일 p.N' 문구."""
    __tablename__ = "chat_messages"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    role       = Column(String(10), nullable=False)
    text       = Column(Text, nullable=False)
    sources    = Column(Text, nullable=True)
    created_at = Column(DateTime, default=func.now())
