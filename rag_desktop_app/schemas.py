from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime


@dataclass
class DocumentSchema:
    id: int
    filename: str
    stored_path: str
    file_type: str
    file_size: int
    status: str
    chunk_count: int = 0
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None


@dataclass
class PageText:
    page_num: int
    raw_text: str


@dataclass
class ChunkSchema:
    id: Optional[int]
    document_id: int
    content: str
    page_num: Optional[int]
    chunk_index: int
    token_count: int
    vector_index: Optional[int] = None


@dataclass
class ChunkResult:
    chunk_id: int
    content: str
    page_num: Optional[int]
    score: float
    document_id: int


@dataclass
class AnswerSchema:
    answer: str
    sources: List[ChunkResult] = field(default_factory=list)


@dataclass
class SummarySchema:
    summary_text: str
    chunk_count: int
    processing_time: float


@dataclass
class CategorySchema:
    id: int
    name: str
    color: str
    document_count: int = 0
    created_at: Optional[datetime] = None


@dataclass
class CategoryCreate:
    name: str
    color: str = "#888888"


# ── PLAN_14: 주요 연락처 ─────────────────────────────────────────────────────


@dataclass
class ContactSchema:
    id: int
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    created_at: Optional[datetime] = None
