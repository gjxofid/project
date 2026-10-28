"""
공통 pytest fixtures — test_e2e.py, test_category_service.py 등에서 자동 사용
"""
import pytest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture(scope="function")
def tmp_dirs(tmp_path):
    """임시 uploads, indexes, models 디렉토리"""
    uploads = tmp_path / "uploads"
    indexes = tmp_path / "indexes"
    models_dir = tmp_path / "models"
    uploads.mkdir()
    indexes.mkdir()
    models_dir.mkdir()
    return {"uploads": uploads, "indexes": indexes, "models": models_dir, "base": tmp_path}


@pytest.fixture(scope="function")
def test_db(tmp_dirs, monkeypatch):
    """임시 SQLite DB — 각 테스트 독립 실행, 실제 DB 오염 없음"""
    db_path = tmp_dirs["base"] / "test.db"
    test_db_url = f"sqlite:///{db_path}"

    monkeypatch.setattr("config.DB_PATH", db_path)
    monkeypatch.setattr("config.DATABASE_URL", test_db_url)
    monkeypatch.setattr("config.UPLOADS_DIR", tmp_dirs["uploads"])
    monkeypatch.setattr("config.INDEXES_DIR", tmp_dirs["indexes"])

    from sqlalchemy import event, text
    import database
    import models  # noqa — 테이블 등록
    test_engine = create_engine(test_db_url, connect_args={"check_same_thread": False})

    @event.listens_for(test_engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        dbapi_conn.execute("PRAGMA foreign_keys = ON")
    TestSession = sessionmaker(bind=test_engine)
    monkeypatch.setattr("database.engine", test_engine)
    monkeypatch.setattr("database.SessionLocal", TestSession)
    database.Base.metadata.create_all(bind=test_engine)

    # 각 서비스 모듈에 직접 임포트된 SessionLocal도 교체
    import services.document_service
    import services.category_service
    import services.embedding_service
    import services.index_service
    import services.search_service
    import services.rag_service
    import services.summary_service
    import services.contact_service
    import services.followup_service
    monkeypatch.setattr(services.document_service, "SessionLocal", TestSession)
    monkeypatch.setattr(services.category_service, "SessionLocal", TestSession)
    monkeypatch.setattr(services.search_service, "SessionLocal", TestSession)
    monkeypatch.setattr(services.summary_service, "SessionLocal", TestSession)
    monkeypatch.setattr(services.contact_service, "SessionLocal", TestSession)
    monkeypatch.setattr(services.followup_service, "SessionLocal", TestSession)

    # import 시점에 복사된 경로도 교체 — 안 하면 테스트가 실제 data/indexes·uploads 를 지운다
    monkeypatch.setattr(services.document_service, "UPLOADS_DIR", tmp_dirs["uploads"])
    monkeypatch.setattr(services.document_service, "INDEXES_DIR", tmp_dirs["indexes"])
    monkeypatch.setattr(services.index_service, "INDEXES_DIR", tmp_dirs["indexes"])
    monkeypatch.setattr(services.index_service, "_index_cache", {})
    monkeypatch.setattr(services.search_service, "_bm25_cache", {})

    yield test_engine

    database.Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def sample_pdf(tmp_dirs):
    """최소 유효 PDF 파일 생성 (reportlab 불필요)"""
    pdf_path = tmp_dirs["uploads"] / "test_sample.pdf"
    # 텍스트가 포함된 최소 PDF
    minimal_pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R"
        b"/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
        b"4 0 obj<</Length 56>>stream\n"
        b"BT /F1 12 Tf 100 700 Td (Test document for RAG system testing.) Tj ET\n"
        b"endstream\nendobj\n"
        b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000295 00000 n \n"
        b"0000000403 00000 n \n"
        b"trailer<</Size 6/Root 1 0 R>>\n"
        b"startxref\n475\n%%EOF"
    )
    pdf_path.write_bytes(minimal_pdf)
    return str(pdf_path)


@pytest.fixture
def sample_docx(tmp_dirs):
    """python-docx로 테스트용 DOCX 생성"""
    from docx import Document as DocxDoc
    docx_path = tmp_dirs["uploads"] / "test_sample.docx"
    doc = DocxDoc()
    doc.add_heading("테스트 문서", 0)
    doc.add_paragraph("이것은 RAG 시스템 테스트를 위한 샘플 문서입니다.")
    doc.add_paragraph("검색 기능이 올바르게 동작하는지 확인합니다.")
    doc.add_paragraph("인공지능 기반 문서 분석 시스템의 성능을 평가합니다.")
    doc.save(str(docx_path))
    return str(docx_path)
