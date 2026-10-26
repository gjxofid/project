"""PLAN_15 M1 — 메일 첨부 도우미.

- suggest_documents: 메일 입력 내용의 단어와 업로드 문서 파일명을 비교해 첨부 후보 추천
- create_quote_file: 견적서 상황 입력값으로 xlsx 견적서 생성 (core/file_creator)
- export_document: 업로드 문서(UUID 이름으로 저장됨)를 원래 파일명으로 복사해 첨부용으로 꺼냄
"""
import filecmp
import re
import shutil
from datetime import date
from pathlib import Path
from typing import List

from core.file_creator import create_file, safe_filename
from schemas import DocumentSchema
from services.document_service import get_all_documents


ATTACH_DIR = Path.home() / "Documents" / "SecondMind 메일 첨부"

_STOPWORDS = {
    "관련", "요청", "보내기", "드립니다", "부탁", "확인", "메일", "자료", "문서", "파일",
    "내용", "일정", "회신", "기한", "견적", "안녕하세요",
}


def _words(text: str) -> List[str]:
    words = re.findall(r"[가-힣A-Za-z0-9]{2,}", text.lower())
    return [w for w in dict.fromkeys(words) if w not in _STOPWORDS]


def suggest_documents(text: str, limit: int = 5) -> List[DocumentSchema]:
    """파일명에 입력 단어가 많이 들어간 문서 순. 일치 없으면 빈 목록."""
    words = _words(text)
    if not words:
        return []
    scored = []
    for doc in get_all_documents():
        stem = Path(doc.filename).stem.lower()
        score = sum(1 for w in words if w in stem)
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda x: (-x[0], x[1].filename))
    return [d for _, d in scored[:limit]]


def create_quote_file(client: str, item: str, amount: str, due: str,
                      directory: Path = None) -> Path:
    """견적서 xlsx 생성. 같은 이름이 있으면 _2, _3 … 을 붙인다."""
    directory = Path(directory or ATTACH_DIR)
    client = client.strip() or "거래처"
    # 탭 구분: parse_rows 가 따옴표를 해석하지 않으므로 값에 " , 가 있어도 칸이 깨지지 않는다
    rows = [
        "항목\t내용",
        f"거래처\t{client}",
        f"품목\t{item.strip()}",
        f"견적 금액\t{amount.strip()}",
        f"회신 기한\t{due.strip()}",
        f"작성일\t{date.today().isoformat()}",
    ]
    base = f"견적서_{client}"
    name, n = base, 2
    while (directory / safe_filename(name, "xlsx")).exists():
        name, n = f"{base}_{n}", n + 1
    return create_file(directory, name, "xlsx", title="견적서", body="\n".join(rows))


def _unique(directory: Path, filename: str) -> Path:
    path = directory / filename
    stem, suffix, n = path.stem, path.suffix, 2
    while path.exists():
        path = directory / f"{stem}_{n}{suffix}"
        n += 1
    return path


def export_document(doc: DocumentSchema, directory: Path = None) -> Path:
    """첨부용 사본. 같은 이름의 사본이 이미 있고 내용이 같으면 그대로 재사용."""
    directory = Path(directory or ATTACH_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    src = Path(doc.stored_path)
    existing = directory / doc.filename
    if existing.exists() and filecmp.cmp(existing, src, shallow=False):
        return existing
    dst = _unique(directory, doc.filename)
    shutil.copy2(src, dst)
    return dst
