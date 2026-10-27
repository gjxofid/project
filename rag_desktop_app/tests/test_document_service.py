"""문서 저장·삭제·검색 회귀 테스트 (감사 지적 사항)."""
import numpy as np
import pytest

import database
import models
import services.document_service as ds


def _doc(db, name="a.pdf", status=models.DocumentStatus.READY):
    d = models.Document(filename=name, stored_path=f"/nope/{name}", file_type=models.FileType.PDF,
                        file_size=1, status=status)
    db.add(d)
    db.commit()
    return d


def test_delete_document_removes_summary_cache(test_db, monkeypatch, tmp_dirs):
    """지운 문서의 요약이 같은 id 를 받은 새 문서에 뜨면 안 된다."""
    monkeypatch.setattr(ds, "INDEXES_DIR", tmp_dirs["indexes"])
    db = database.SessionLocal()
    d = _doc(db)
    db.add(models.SummaryCache(document_id=d.id, summary_text="OLD", chunk_count=1, processing_time=1))
    db.commit()
    doc_id = d.id
    db.close()

    assert ds.delete_document(doc_id)

    db = database.SessionLocal()
    assert db.query(models.SummaryCache).count() == 0
    db.close()


def test_reset_for_reprocess_clears_derived_data_only(test_db, monkeypatch, tmp_dirs):
    """다시 처리 준비: 청크·요약·색인은 지우고 원본·카테고리는 남긴다 (중복 청크 방지)."""
    monkeypatch.setattr(ds, "INDEXES_DIR", tmp_dirs["indexes"])
    db = database.SessionLocal()
    d = _doc(db)
    cat = models.Category(name="수업", color="#888888")
    db.add(cat)
    db.commit()
    db.add_all([
        models.Chunk(document_id=d.id, content="옛 청크", page_num=1, chunk_index=0,
                     token_count=2, vector_index=0),
        models.SummaryCache(document_id=d.id, summary_text="옛 요약", chunk_count=1, processing_time=1),
        models.DocumentCategory(document_id=d.id, category_id=cat.id),
    ])
    d.chunk_count = 1
    d.error_message = "옛 오류"
    db.commit()
    doc_id = d.id
    db.close()
    index = tmp_dirs["indexes"] / f"{doc_id}.faiss"
    index.write_bytes(b"x")

    assert ds.reset_for_reprocess(doc_id)

    db = database.SessionLocal()
    doc = db.get(models.Document, doc_id)
    assert (doc.status, doc.chunk_count, doc.error_message) == (models.DocumentStatus.UPLOADED, 0, None)
    assert db.query(models.Chunk).count() == 0
    assert db.query(models.SummaryCache).count() == 0
    assert db.query(models.DocumentCategory).count() == 1    # 카테고리는 그대로
    db.close()
    assert not index.exists()
    assert not ds.reset_for_reprocess(9999)


def test_delete_document_keeps_file_when_db_fails(test_db, monkeypatch, tmp_dirs):
    """DB 삭제가 실패하면 파일도 남아 있어야 한다 (열리지 않는 유령 문서 방지)."""
    f = tmp_dirs["uploads"] / "x.pdf"
    f.write_bytes(b"%PDF")
    db = database.SessionLocal()
    d = _doc(db)
    d.stored_path = str(f)
    db.commit()
    doc_id = d.id
    db.close()

    real = database.SessionLocal

    def failing_session():
        s = real()
        s.commit = lambda: (_ for _ in ()).throw(RuntimeError("database is locked"))
        return s

    monkeypatch.setattr(ds, "SessionLocal", failing_session)
    with pytest.raises(RuntimeError):
        ds.delete_document(doc_id)
    assert f.exists()


def test_save_document_restores_file_when_db_fails(test_db, monkeypatch, tmp_dirs, sample_pdf):
    """DB 기록이 실패하면 옮긴 원본을 제자리로 돌려놓는다."""
    monkeypatch.setattr(ds, "UPLOADS_DIR", tmp_dirs["uploads"] / "store")
    (tmp_dirs["uploads"] / "store").mkdir()

    class Boom:
        def add(self, _): pass
        def commit(self): raise RuntimeError("database is locked")
        def rollback(self): pass
        def close(self): pass

    monkeypatch.setattr(ds, "SessionLocal", Boom)
    with pytest.raises(RuntimeError):
        ds.save_document(sample_pdf, move=True)
    assert (tmp_dirs["uploads"] / "test_sample.pdf").exists()
    assert list((tmp_dirs["uploads"] / "store").iterdir()) == []


def test_hybrid_search_ranks_across_documents(test_db, monkeypatch):
    """관련 없는 문서의 1등 청크가 관련 있는 문서의 2등 청크를 밀어내면 안 된다."""
    faiss = pytest.importorskip("faiss")
    pytest.importorskip("rank_bm25")
    import services.search_service as ss

    db = database.SessionLocal()
    a, b = _doc(db, "견적.pdf"), _doc(db, "점심.pdf")
    rows = [(a, "견적 금액 안내", [1.0, 0.0]), (a, "견적 금액 정리", [0.9, 0.436]),
            (b, "점심 메뉴 추천", [0.0, 1.0])]
    vecs = {a.id: [], b.id: []}
    for doc, text, vec in rows:
        i = len(vecs[doc.id])
        db.add(models.Chunk(document_id=doc.id, content=text, page_num=1, chunk_index=i,
                            token_count=3, vector_index=i))
        vecs[doc.id].append(vec)
    db.commit()
    indexes = {}
    for doc_id, v in vecs.items():
        idx = faiss.IndexFlatIP(2)
        idx.add(np.array(v, dtype=np.float32))
        indexes[doc_id] = idx
    a_id = a.id
    db.close()

    monkeypatch.setattr(ss, "embed_query", lambda q: np.array([1.0, 0.0], dtype=np.float32))
    monkeypatch.setattr(ss, "load_index", lambda doc_id: indexes[doc_id])

    got = ss.search("견적 금액", top_k=2)
    assert [r.document_id for r in got] == [a_id, a_id]


def test_search_skips_index_with_other_dimension(test_db, monkeypatch):
    """임베딩 모델을 바꿔 색인(2차원)과 질문(3차원) 차원이 다르면 그 문서만 건너뛴다 — 전체 검색이 멈추지 않게."""
    faiss = pytest.importorskip("faiss")
    pytest.importorskip("rank_bm25")
    import services.search_service as ss

    db = database.SessionLocal()
    old, new = _doc(db, "옛 모델.pdf"), _doc(db, "새 모델.pdf")
    for d in (old, new):
        db.add(models.Chunk(document_id=d.id, content="견적 금액 안내", page_num=1, chunk_index=0,
                            token_count=3, vector_index=0))
    db.commit()
    idx_old, idx_new = faiss.IndexFlatIP(2), faiss.IndexFlatIP(3)
    idx_old.add(np.array([[1.0, 0.0]], dtype=np.float32))
    idx_new.add(np.array([[1.0, 0.0, 0.0]], dtype=np.float32))
    indexes = {old.id: idx_old, new.id: idx_new}
    new_id = new.id
    db.close()
    monkeypatch.setattr(ss, "embed_query", lambda q: np.array([1.0, 0.0, 0.0], dtype=np.float32))
    monkeypatch.setattr(ss, "load_index", lambda doc_id: indexes[doc_id])

    for hybrid in (True, False):
        got = ss.search("견적", top_k=5, use_hybrid=hybrid)
        assert {r.document_id for r in got} == {new_id}
