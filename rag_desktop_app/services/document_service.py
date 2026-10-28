import os
import shutil
import uuid
from pathlib import Path
from typing import List

from database import SessionLocal
from models import Document, DocumentStatus, FileType, Chunk, DocumentCategory, SummaryCache
from schemas import DocumentSchema
from config import UPLOADS_DIR, INDEXES_DIR, SUPPORTED_EXTENSIONS, MAX_FILE_SIZE_MB


def save_document(file_path: str, move: bool = True) -> DocumentSchema:
    ext = Path(file_path).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"지원하지 않는 파일 형식입니다: {ext}")
    file_size = os.path.getsize(file_path)
    if file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"파일 크기가 {MAX_FILE_SIZE_MB}MB를 초과합니다.")
    file_type = FileType.PDF if ext == ".pdf" else FileType.DOCX
    stored_name = f"{uuid.uuid4()}{ext}"
    stored_path = UPLOADS_DIR / stored_name
    if move:
        shutil.move(file_path, stored_path)
    else:
        shutil.copy2(file_path, stored_path)

    db = SessionLocal()
    try:
        doc = Document(
            filename=Path(file_path).name,
            stored_path=str(stored_path),
            file_type=file_type,
            file_size=file_size,
            status=DocumentStatus.UPLOADED,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return _to_schema(doc)
    except Exception:
        # DB 기록 실패 시 원본을 제자리로 — 사용자 파일이 UUID 이름으로 사라지지 않게
        db.rollback()
        if move:
            shutil.move(stored_path, file_path)
        else:
            stored_path.unlink(missing_ok=True)
        raise
    finally:
        db.close()


def get_all_documents() -> List[DocumentSchema]:
    db = SessionLocal()
    try:
        docs = db.query(Document).order_by(Document.created_at.desc()).all()
        return [_to_schema(d) for d in docs]
    finally:
        db.close()


def search_documents_by_name(query: str) -> List[DocumentSchema]:
    """파일명으로 문서 검색 (대소문자 무시, 부분 일치)."""
    db = SessionLocal()
    try:
        docs = (
            db.query(Document)
            .filter(Document.filename.ilike(f"%{query.replace('%', r'\%').replace('_', r'\_')}%", escape="\\"))
            .order_by(Document.created_at.desc())
            .all()
        )
        return [_to_schema(d) for d in docs]
    finally:
        db.close()


def get_document(doc_id: int) -> DocumentSchema:
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            raise ValueError(f"문서 ID {doc_id}를 찾을 수 없습니다.")
        return _to_schema(doc)
    finally:
        db.close()


def update_status(doc_id: int, status: str):
    db = SessionLocal()
    try:
        db.query(Document).filter(Document.id == doc_id).update({"status": status})
        db.commit()
    finally:
        db.close()


def update_chunk_count(doc_id: int, count: int):
    db = SessionLocal()
    try:
        db.query(Document).filter(Document.id == doc_id).update({"chunk_count": count})
        db.commit()
    finally:
        db.close()


def set_error(doc_id: int, message: str):
    db = SessionLocal()
    try:
        db.query(Document).filter(Document.id == doc_id).update({"error_message": message})
        db.commit()
    finally:
        db.close()


def delete_document(doc_id: int) -> bool:
    """문서 완전 삭제: 파일 + FAISS 인덱스 + DB 레코드"""
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return False
        stored = Path(doc.stored_path)

        # DB 먼저 — 커밋이 실패하면 파일도 그대로 남아 문서가 온전히 유지된다
        db.query(DocumentCategory).filter(DocumentCategory.document_id == doc_id).delete()
        db.query(Chunk).filter(Chunk.document_id == doc_id).delete()
        db.query(SummaryCache).filter(SummaryCache.document_id == doc_id).delete()
        db.delete(doc)
        db.commit()

        stored.unlink(missing_ok=True)
        (INDEXES_DIR / f"{doc_id}.faiss").unlink(missing_ok=True)

        # 메모리 인덱스 캐시 제거
        try:
            from services.index_service import _index_cache
            _index_cache.pop(doc_id, None)
        except Exception:
            pass
        from services.search_service import invalidate_bm25_cache
        invalidate_bm25_cache()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def reset_for_reprocess(doc_id: int) -> bool:
    """다시 처리 준비: 원본 파일·카테고리는 두고 청크·요약 캐시·FAISS 색인만 지운다.

    지우지 않고 다시 처리하면 chunk_document 가 청크를 중복 저장한다.
    """
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return False
        db.query(Chunk).filter(Chunk.document_id == doc_id).delete()
        db.query(SummaryCache).filter(SummaryCache.document_id == doc_id).delete()
        doc.status = DocumentStatus.UPLOADED
        doc.chunk_count = 0
        doc.error_message = None
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    (INDEXES_DIR / f"{doc_id}.faiss").unlink(missing_ok=True)
    try:
        from services.index_service import _index_cache
        _index_cache.pop(doc_id, None)
    except Exception:
        pass
    from services.search_service import invalidate_bm25_cache
    invalidate_bm25_cache()
    return True


def get_chunks_by_document(doc_id: int) -> list:
    """문서 뷰어용: 해당 문서의 모든 청크를 (chunk_index 순) 반환."""
    db = SessionLocal()
    try:
        chunks = (
            db.query(Chunk)
            .filter(Chunk.document_id == doc_id)
            .order_by(Chunk.chunk_index)
            .all()
        )
        return [
            {
                "chunk_index": c.chunk_index,
                "page_num":    c.page_num,
                "content":     c.content,
                "token_count": c.token_count,
            }
            for c in chunks
        ]
    finally:
        db.close()


def _to_schema(doc: Document) -> DocumentSchema:
    return DocumentSchema(
        id=doc.id,
        filename=doc.filename,
        stored_path=doc.stored_path,
        file_type=doc.file_type.value if doc.file_type else "",
        file_size=doc.file_size,
        status=doc.status.value if doc.status else "",
        chunk_count=doc.chunk_count or 0,
        error_message=doc.error_message,
        created_at=doc.created_at,
    )
