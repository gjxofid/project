"""PLAN_15 M3 — 회신 대기 업무 상태 서비스 (Qt 비의존)."""
import re
from datetime import date, timedelta
from typing import List, Optional

from database import SessionLocal
from models import Contact, FollowUp, FollowUpStatus
from schemas import FollowUpSchema

# 날짜 패턴: "N월 N일", "N/N", "N-N", "N.N", "YYYY/N/N", "YYYY-N-N"
_DATE_RE = re.compile(r"(?:\d{4}\s*[-/.년]\s*)?(\d{1,2})[월/\-\.][\s]*(\d{1,2})일?")

# 상황별 기본 대기 일수
_DEFAULT_DAYS = {
    "quote":   3,
    "meeting": 2,
    "request": 3,
}


def parse_due(text: str, today: date, situation: str = "") -> date:
    """텍스트에서 'N월 N일' 추출 → date. 못 찾으면 default_due(situation).

    연도는 올해, 이미 지난 날짜면 내년.
    """
    m = _DATE_RE.search(text or "")
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        try:
            d = date(today.year, month, day)
            if d < today:
                d = date(today.year + 1, month, day)
            return d
        except ValueError:
            pass
    return default_due(situation, today)


def default_due(situation: str, today: date) -> date:
    """상황별 기본 due_date."""
    return today + timedelta(days=_DEFAULT_DAYS.get(situation, 3))


def should_followup(situation: str) -> bool:
    """보내기 시 회신 대기 체크박스 기본값."""
    return situation in ("quote", "meeting", "request")


def create(
    to_email: str,
    subject: str,
    situation: str,
    due_date: date,
    contact_id: Optional[int] = None,
) -> FollowUpSchema:
    with SessionLocal() as db:
        fu = FollowUp(
            contact_id=contact_id,
            to_email=to_email,
            subject=subject,
            situation=situation,
            status=FollowUpStatus.WAITING,
            due_date=due_date,
        )
        db.add(fu)
        db.commit()
        db.refresh(fu)
        return FollowUpSchema.model_validate(fu)


def list_open(limit: int = 20) -> List[FollowUpSchema]:
    """WAITING·IN_PROGRESS 항목을 기한순(오래된 것 먼저)으로 반환. 연락처 이름을 함께 싣는다."""
    from sqlalchemy import asc
    with SessionLocal() as db:
        rows = (
            db.query(FollowUp, Contact.name)
            .outerjoin(Contact, Contact.id == FollowUp.contact_id)
            .filter(FollowUp.status != FollowUpStatus.DONE)
            .order_by(asc(FollowUp.due_date), asc(FollowUp.id))
            .limit(limit)
            .all()
        )
        return [FollowUpSchema.model_validate(fu, contact_name=name) for fu, name in rows]


def set_status(followup_id: int, status: FollowUpStatus) -> None:
    from datetime import datetime
    with SessionLocal() as db:
        fu = db.get(FollowUp, followup_id)
        if fu:
            fu.status = status
            # 완료로 바꿀 때만 시각을 남기고, 다시 열면 지운다
            fu.done_at = datetime.now() if status == FollowUpStatus.DONE else None
            db.commit()


def set_due(followup_id: int, due_date: date) -> None:
    with SessionLocal() as db:
        fu = db.get(FollowUp, followup_id)
        if fu:
            fu.due_date = due_date
            db.commit()


def delete(followup_id: int) -> None:
    with SessionLocal() as db:
        fu = db.get(FollowUp, followup_id)
        if fu:
            db.delete(fu)
            db.commit()
