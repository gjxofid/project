from typing import List
from database import SessionLocal
from models import Category, DocumentCategory, Document, DocumentStatus
from schemas import CategorySchema, CategoryCreate, DocumentSchema


def create_category(name: str, color: str = "#888888") -> CategorySchema:
    """카테고리 생성. 이름 중복 시 ValueError 발생."""
    db = SessionLocal()
    try:
        existing = db.query(Category).filter(Category.name == name).first()
        if existing:
            raise ValueError(f"카테고리 이름 '{name}'이 이미 존재합니다.")
        cat = Category(name=name, color=color)
        db.add(cat)
        db.commit()
        db.refresh(cat)
        return _to_schema(cat, db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_all_categories() -> List[CategorySchema]:
    """모든 카테고리 목록 반환 (문서 수 포함)."""
    db = SessionLocal()
    try:
        cats = db.query(Category).order_by(Category.created_at.asc()).all()
        return [_to_schema(c, db) for c in cats]
    finally:
        db.close()


def get_category(cat_id: int) -> CategorySchema:
    db = SessionLocal()
    try:
        cat = db.query(Category).filter(Category.id == cat_id).first()
        if not cat:
            raise ValueError(f"카테고리 ID {cat_id}를 찾을 수 없습니다.")
        return _to_schema(cat, db)
    finally:
        db.close()


def update_category(cat_id: int, name: str, color: str) -> CategorySchema:
    """카테고리 이름·색상 수정."""
    db = SessionLocal()
    try:
        cat = db.query(Category).filter(Category.id == cat_id).first()
        if not cat:
            raise ValueError(f"카테고리 ID {cat_id}를 찾을 수 없습니다.")
        # 이름 중복 검사 (자기 자신 제외)
        dup = db.query(Category).filter(Category.name == name, Category.id != cat_id).first()
        if dup:
            raise ValueError(f"카테고리 이름 '{name}'이 이미 존재합니다.")
        cat.name = name
        cat.color = color
        db.commit()
        db.refresh(cat)
        return _to_schema(cat, db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def delete_category(cat_id: int) -> bool:
    """카테고리 삭제. 연결된 문서의 할당만 해제, 문서 자체는 삭제하지 않음."""
    db = SessionLocal()
    try:
        cat = db.query(Category).filter(Category.id == cat_id).first()
        if not cat:
            return False
        db.query(DocumentCategory).filter(DocumentCategory.category_id == cat_id).delete()
        db.delete(cat)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def assign_categories(doc_id: int, category_ids: List[int]) -> bool:
    """문서에 카테고리 할당 (기존 할당 전체 교체)."""
    db = SessionLocal()
    try:
        db.query(DocumentCategory).filter(DocumentCategory.document_id == doc_id).delete()
        for cat_id in category_ids:
            db.add(DocumentCategory(document_id=doc_id, category_id=cat_id))
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_documents_by_category(cat_id: int) -> List[DocumentSchema]:
    """특정 카테고리에 속한 문서 목록 반환."""
    from schemas import DocumentSchema as DS
    db = SessionLocal()
    try:
        rows = (
            db.query(Document)
            .join(DocumentCategory, Document.id == DocumentCategory.document_id)
            .filter(DocumentCategory.category_id == cat_id)
            .order_by(Document.created_at.desc())
            .all()
        )
        return [
            DS(
                id=d.id,
                filename=d.filename,
                stored_path=d.stored_path,
                file_type=d.file_type.value if d.file_type else "",
                file_size=d.file_size,
                status=d.status.value if d.status else "",
                chunk_count=d.chunk_count or 0,
                error_message=d.error_message,
                created_at=d.created_at,
            )
            for d in rows
        ]
    finally:
        db.close()


def get_categories_for_document(doc_id: int) -> List[CategorySchema]:
    """문서에 할당된 카테고리 목록 반환."""
    db = SessionLocal()
    try:
        cats = (
            db.query(Category)
            .join(DocumentCategory, Category.id == DocumentCategory.category_id)
            .filter(DocumentCategory.document_id == doc_id)
            .all()
        )
        return [_to_schema(c, db) for c in cats]
    finally:
        db.close()


def _to_schema(cat: Category, db) -> CategorySchema:
    count = db.query(DocumentCategory).filter(DocumentCategory.category_id == cat.id).count()
    return CategorySchema(
        id=cat.id,
        name=cat.name,
        color=cat.color,
        document_count=count,
        created_at=cat.created_at,
    )
