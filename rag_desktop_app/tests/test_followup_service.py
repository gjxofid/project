"""PLAN_15 M3 — followup_service 테스트."""
from datetime import date, timedelta

from services import followup_service
from models import FollowUpStatus


def test_parse_due_extracts_date():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("11월 5일까지 회신 부탁드립니다", today) == date(2026, 11, 5)


def test_parse_due_past_date_wraps_to_next_year():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("1월 3일 마감", today) == date(2027, 1, 3)


def test_parse_due_no_date_returns_default():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("안녕하세요", today) == today + timedelta(days=3)


def test_parse_due_invalid_date_returns_default():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("13월 99일", today) == today + timedelta(days=3)


def test_should_followup_true_for_quote():
    assert followup_service.should_followup("quote") is True


def test_should_followup_true_for_request():
    assert followup_service.should_followup("request") is True


def test_should_followup_false_for_apology():
    assert followup_service.should_followup("apology") is False


def test_create_and_list_open(test_db):
    today = date.today()
    fu = followup_service.create(
        to_email="test@example.com",
        subject="견적서 확인 요청",
        situation="quote",
        due_date=today + timedelta(days=3),
    )
    assert fu.id is not None
    items = followup_service.list_open()
    assert any(i.id == fu.id for i in items)


def test_set_status_done(test_db):
    today = date.today()
    fu = followup_service.create(
        to_email="a@b.com", subject="미팅 요청", situation="meeting",
        due_date=today + timedelta(days=2),
    )
    followup_service.set_status(fu.id, FollowUpStatus.DONE)
    items = followup_service.list_open()
    assert not any(i.id == fu.id for i in items)


def test_delete(test_db):
    today = date.today()
    fu = followup_service.create(
        to_email="c@d.com", subject="자료 요청", situation="material",
        due_date=today + timedelta(days=3),
    )
    followup_service.delete(fu.id)
    items = followup_service.list_open()
    assert not any(i.id == fu.id for i in items)


def test_contact_cascade_delete(test_db):
    """연락처 삭제 시 followup CASCADE 확인."""
    from models import Contact
    from database import SessionLocal

    with SessionLocal() as db:
        contact = Contact(name="홍길동", email="hong@test.com")
        db.add(contact)
        db.commit()
        db.refresh(contact)
        contact_id = contact.id

    today = date.today()
    fu = followup_service.create(
        to_email="hong@test.com", subject="test", situation="quote",
        due_date=today + timedelta(days=1), contact_id=contact_id,
    )

    with SessionLocal() as db:
        contact = db.get(Contact, contact_id)
        db.delete(contact)
        db.commit()

    items = followup_service.list_open()
    assert not any(i.id == fu.id for i in items)


def test_mail_sent_signal_emits_on_accepted(test_db, monkeypatch):
    """ContactPanel._open_contact: MailComposeDialog Accepted → mail_sent emit."""
    import sys
    from unittest.mock import MagicMock, patch
    from PySide6.QtWidgets import QApplication, QDialog
    from schemas import ContactSchema

    QApplication.instance() or QApplication(sys.argv)

    contact = ContactSchema(id=1, name="홍길동", email="hong@test.com", phone=None)

    fake_dlg = MagicMock()
    fake_dlg.exec.return_value = QDialog.Accepted

    import gui.mail_compose_dialog as _mcd
    with patch.object(_mcd, "MailComposeDialog", return_value=fake_dlg):
        from gui.contact_widget import ContactPanel
        panel = ContactPanel()
        emitted = []
        panel.mail_sent.connect(lambda: emitted.append(1))
        panel._open_contact(contact)

    assert len(emitted) == 1


def test_list_open_carries_contact_name(test_db):
    """카드는 메일 주소가 아니라 연락처 이름을 보여준다 — 연락처가 없으면 None."""
    from models import Contact
    from database import SessionLocal

    with SessionLocal() as db:
        c = Contact(name="김지도 교수님", email="prof@univ.ac.kr")
        db.add(c)
        db.commit()
        cid = c.id
    today = date.today()
    followup_service.create(to_email="prof@univ.ac.kr", subject="견적", situation="quote",
                            due_date=today, contact_id=cid)
    followup_service.create(to_email="x@y.com", subject="자유", situation="free",
                            due_date=today + timedelta(days=1))
    items = followup_service.list_open()
    assert [(i.contact_name, i.to_email) for i in items] == [
        ("김지도 교수님", "prof@univ.ac.kr"), (None, "x@y.com")]


def test_reopen_clears_done_at(test_db):
    from database import SessionLocal
    from models import FollowUp

    fu = followup_service.create(to_email="a@b.com", subject="s", situation="quote",
                                 due_date=date.today())
    followup_service.set_status(fu.id, FollowUpStatus.DONE)
    followup_service.set_status(fu.id, FollowUpStatus.IN_PROGRESS)
    with SessionLocal() as db:
        row = db.get(FollowUp, fu.id)
        assert row.status == FollowUpStatus.IN_PROGRESS and row.done_at is None


def test_parse_due_slash_format():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("2026/11/02 까지", today) == date(2026, 11, 2)


def test_parse_due_dash_format():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("2026-11-02 마감", today) == date(2026, 11, 2)


def test_parse_due_dot_format():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("11.2 까지", today) == date(2026, 11, 2)


def test_parse_due_dotted_year_and_korean_year():
    today = date(2026, 10, 27)
    assert followup_service.parse_due("2026.11.02", today) == date(2026, 11, 2)
    assert followup_service.parse_due("2026년 11월 2일(월)", today) == date(2026, 11, 2)
