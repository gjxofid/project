from typing import List
from database import SessionLocal
from models import Document, Chunk
from schemas import PageText, ChunkSchema
from core.text_extractor import TextExtractor
from core.preprocessor import Preprocessor
from core.chunker import Chunker


def extract_text(doc_id: int) -> List[PageText]:
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            raise ValueError(f"문서 ID {doc_id}를 찾을 수 없습니다.")
        return TextExtractor.extract(doc.stored_path, doc.file_type.value)
    finally:
        db.close()


def chunk_document(doc_id: int, pages: List[PageText]) -> List[ChunkSchema]:
    preprocessor = Preprocessor()
    chunker = Chunker()

    all_chunks: List[ChunkSchema] = []
    db = SessionLocal()
    try:
        for page in pages:
            clean_text = preprocessor.clean(page.raw_text)
            if not clean_text.strip():
                continue
            chunks = chunker.split(clean_text, page_num=page.page_num, doc_id=doc_id)
            all_chunks.extend(chunks)

        # 인덱스 재부여 및 DB 저장 (vector_index = FAISS 내 위치)
        for idx, chunk in enumerate(all_chunks):
            chunk.chunk_index = idx
            chunk.vector_index = idx  # FAISS 위치와 동일하게 명시적 저장
            db_chunk = Chunk(
                document_id=doc_id,
                content=chunk.content,
                page_num=chunk.page_num,
                chunk_index=idx,
                token_count=chunk.token_count,
                vector_index=idx,
            )
            db.add(db_chunk)
        db.commit()

        # id 갱신 (chunk_index 순서 보장)
        db.expire_all()
        db_chunks = (
            db.query(Chunk)
            .filter(Chunk.document_id == doc_id)
            .order_by(Chunk.chunk_index)
            .all()
        )
        for i, c in enumerate(db_chunks):
            all_chunks[i].id = c.id

        return all_chunks
    finally:
        db.close()
