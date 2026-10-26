"""PLAN_14 — 주요 연락처 저장/검색.

규칙:
  - 이름 필수
  - 메일·전화번호 중 하나 이상 (둘 다 있어도 됨)
  - 검색은 이름·메일·전화번호 부분 일치 (전화번호는 숫자만 비교 → '01012' 로 '010-1234' 검색 가능)
"""
import re
from typing import List, Optional, Tuple
from urllib.parse import quote

from core.mail_composer import _EMAIL as _EMAIL_RE   # 메일 검수와 같은 규칙
from database import SessionLocal
from models import Contact
from schemas import ContactSchema


_PHONE_RE = re.compile(r"^\+?[\d\s\-().]+$")


def validate_contact(name: str, email: str = "", phone: str = "") -> Tuple[str, Optional[str], Optional[str]]:
    """입력값 정리 + 검증. 정리된 (name, email|None, phone|None) 반환.

    Raises:
        ValueError: 사용자에게 그대로 보여줄 한국어 메시지
    """
    name = (name or "").strip()
    email = (email or "").strip()
    phone = (phone or "").strip()

    if not name:
        raise ValueError("이름을 입력하세요.")
    if not email and not phone:
        raise ValueError("메일 또는 전화번호 중 하나는 입력하세요.")
    if email and not _EMAIL_RE.match(email):
        raise ValueError("메일 주소 형식이 올바르지 않습니다.")
    if phone and (not _PHONE_RE.match(phone) or len(re.sub(r"\D", "", phone)) < 3):
        raise ValueError("전화번호 형식이 올바르지 않습니다.")
    return name, email or None, phone or None


def add_contact(name: str, email: str = "", phone: str = "") -> ContactSchema:
    name, email, phone = validate_contact(name, email, phone)
    db = SessionLocal()
    try:
        row = Contact(name=name, email=email, phone=phone)
        db.add(row)
        db.commit()
        db.refresh(row)
        return _to_schema(row)
    finally:
        db.close()


def update_contact(contact_id: int, name: str, email: str = "", phone: str = "") -> ContactSchema:
    name, email, phone = validate_contact(name, email, phone)
    db = SessionLocal()
    try:
        row = db.query(Contact).filter(Contact.id == contact_id).first()
        if not row:
            raise ValueError(f"연락처 ID {contact_id}를 찾을 수 없습니다.")
        row.name, row.email, row.phone = name, email, phone
        db.commit()
        db.refresh(row)
        return _to_schema(row)
    finally:
        db.close()


def delete_contact(contact_id: int) -> None:
    db = SessionLocal()
    try:
        db.query(Contact).filter(Contact.id == contact_id).delete()
        db.commit()
    finally:
        db.close()


def list_contacts(query: str = "") -> List[ContactSchema]:
    """이름순 정렬. query 가 있으면 이름·메일·전화번호 부분 일치 (대소문자 무시)."""
    db = SessionLocal()
    try:
        rows = [_to_schema(r) for r in db.query(Contact).all()]
    finally:
        db.close()

    q = query.strip().lower()
    if q:
        q_digits = re.sub(r"\D", "", q)
        rows = [
            c for c in rows
            if q in c.name.lower()
            or (c.email and q in c.email.lower())
            or (c.phone and (q in c.phone or (q_digits and q_digits in re.sub(r"\D", "", c.phone))))
        ]
    return sorted(rows, key=lambda c: (c.name.lower(), c.id))


def mailto_url(contact: ContactSchema) -> Optional[str]:
    """메일 앱을 여는 mailto: URL. 메일 주소가 없으면 None."""
    if not contact.email:
        return None
    return "mailto:" + quote(contact.email, safe="@.+-_")


def _to_schema(row: Contact) -> ContactSchema:
    return ContactSchema(
        id=row.id,
        name=row.name,
        email=row.email,
        phone=row.phone,
        created_at=row.created_at,
    )
