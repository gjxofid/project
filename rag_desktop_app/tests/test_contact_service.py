"""PLAN_14 — 주요 연락처 서비스 단위 테스트.

ML 의존성 없이 돌도록 conftest.test_db 대신 경량 SQLite 픽스처를 쓴다.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database
import models  # noqa: F401 — 테이블 등록
from schemas import ContactSchema
from services import contact_service as cs


@pytest.fixture
def db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'contacts.db'}")
    database.Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(cs, "SessionLocal", sessionmaker(bind=engine))
    yield
    engine.dispose()


# ── 검증 ──────────────────────────────────────────────────────────────────────

def test_validate_requires_name():
    with pytest.raises(ValueError, match="이름"):
        cs.validate_contact("  ", email="a@b.com")


def test_validate_requires_email_or_phone():
    with pytest.raises(ValueError, match="하나는"):
        cs.validate_contact("홍길동")


def test_validate_email_only_ok():
    assert cs.validate_contact(" 홍길동 ", email=" a@b.com ") == ("홍길동", "a@b.com", None)


def test_validate_phone_only_ok():
    assert cs.validate_contact("홍길동", phone="010-1234-5678") == ("홍길동", None, "010-1234-5678")


@pytest.mark.parametrize("email", ["abc", "a@b", "a b@c.com", "@c.com"])
def test_validate_bad_email(email):
    with pytest.raises(ValueError, match="메일"):
        cs.validate_contact("홍길동", email=email)


@pytest.mark.parametrize("phone", ["전화", "12", "010-abcd"])
def test_validate_bad_phone(phone):
    with pytest.raises(ValueError, match="전화번호"):
        cs.validate_contact("홍길동", phone=phone)


def test_validate_international_phone_ok():
    assert cs.validate_contact("Kim", phone="+82 (10) 1234.5678")[2] == "+82 (10) 1234.5678"


# ── CRUD ─────────────────────────────────────────────────────────────────────

def test_add_and_list(db):
    c = cs.add_contact("홍길동", email="hong@example.com")
    assert c.id and c.email == "hong@example.com" and c.phone is None
    assert [x.name for x in cs.list_contacts()] == ["홍길동"]


def test_add_invalid_does_not_save(db):
    with pytest.raises(ValueError):
        cs.add_contact("홍길동")
    assert cs.list_contacts() == []


def test_list_sorted_by_name(db):
    for n in ["하나", "가나", "Bob", "alice"]:
        cs.add_contact(n, phone="010-0000-0000")
    assert [c.name for c in cs.list_contacts()] == ["alice", "Bob", "가나", "하나"]


def test_update(db):
    c = cs.add_contact("홍길동", email="a@b.com")
    u = cs.update_contact(c.id, "홍길순", phone="02-123-4567")
    assert (u.name, u.email, u.phone) == ("홍길순", None, "02-123-4567")


def test_update_missing_raises(db):
    with pytest.raises(ValueError, match="찾을 수 없습니다"):
        cs.update_contact(999, "x", email="a@b.com")


def test_delete(db):
    c = cs.add_contact("홍길동", email="a@b.com")
    cs.delete_contact(c.id)
    assert cs.list_contacts() == []


# ── 검색 ──────────────────────────────────────────────────────────────────────

@pytest.fixture
def people(db):
    cs.add_contact("김철수", email="chulsoo@company.com", phone="010-1234-5678")
    cs.add_contact("이영희", email="younghee@school.ac.kr")
    cs.add_contact("Park Minsu", phone="+82 10 9999 0000")


@pytest.mark.parametrize("query,expected", [
    ("철수", ["김철수"]),
    ("COMPANY", ["김철수"]),
    ("park", ["Park Minsu"]),
    ("01012345", ["김철수"]),       # 하이픈 없이 숫자만으로 검색
    ("1234-5678", ["김철수"]),
    ("9999", ["Park Minsu"]),
    (".kr", ["이영희"]),
    ("없는사람", []),
    ("", ["Park Minsu", "김철수", "이영희"]),
])
def test_search(people, query, expected):
    assert [c.name for c in cs.list_contacts(query)] == expected


# ── mailto ───────────────────────────────────────────────────────────────────

def test_mailto_url():
    assert cs.mailto_url(ContactSchema(id=1, name="x", email="a.b+c@d.com")) == "mailto:a.b+c@d.com"


def test_mailto_none_without_email():
    assert cs.mailto_url(ContactSchema(id=1, name="x", phone="010")) is None
