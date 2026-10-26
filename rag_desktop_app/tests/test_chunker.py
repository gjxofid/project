"""청커 회귀 테스트."""
import pytest

from core.chunker import Chunker, _tokenize_count


def test_long_sentence_is_split_to_chunk_size():
    """마침표 없는 표·슬라이드 페이지가 한 덩어리가 되면 임베더가 앞부분만 읽는다."""
    pytest.importorskip("kss")
    pytest.importorskip("langchain_text_splitters")
    text = " ".join(f"항목{i} 매출 {i * 100}만원 담당 김철수" for i in range(80))
    chunker = Chunker(chunk_size=120, chunk_overlap=24)
    chunks = chunker.split(text, page_num=1, doc_id=1)
    assert len(chunks) > 1
    assert all(_tokenize_count(c.content) <= 120 + 24 for c in chunks)
