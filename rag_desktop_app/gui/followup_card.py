"""PLAN_15 M3 — 대시보드 '회신 기다리는 메일' 카드."""
from datetime import date

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMenu,
    QDialog, QDateEdit, QDialogButtonBox,
)
from PySide6.QtCore import Qt, QDate

from models import FollowUpStatus
from services import followup_service

_OVERDUE = "#B5473C"
_TODAY   = "#B9771F"
_MUTED   = "#556170"


def _badge(text: str, color: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"background: {color}; color: #FFF; border-radius: 8px;"
        f" padding: 1px 7px; font-size: 11px; font-weight: bold;"
    )
    lbl.setFixedHeight(18)
    return lbl


class FollowUpCard(QWidget):
    """대시보드 오른쪽: 회신 대기 항목 최대 5줄."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("section_card")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 14, 16, 14)
        self._layout.setSpacing(6)
        self.refresh()

    def refresh(self):
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)

        title = QLabel("회신 기다리는 메일")
        title.setStyleSheet(f"color: {_MUTED}; font-size: 12px; font-weight: bold; background: transparent;")
        self._layout.addWidget(title)

        fetched = followup_service.list_open(limit=6)
        if not fetched:
            empty = QLabel("회신 기다리는 메일이 없어요")
            empty.setStyleSheet(f"color: {_MUTED}; font-size: 12px; background: transparent;")
            empty.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self._layout.addWidget(empty)
            return

        items = fetched[:5]
        extra = len(fetched) - 5  # 6번째가 있으면 extra=1, 없으면 ≤0

        today = date.today()
        for fu in items:
            row = QHBoxLayout()
            row.setSpacing(6)

            name = fu.contact_name or fu.to_email
            name_lbl = QLabel(name if len(name) <= 10 else name[:9] + "…")
            name_lbl.setStyleSheet("font-size: 12px; font-weight: bold; background: transparent;")
            name_lbl.setToolTip(f"{fu.to_email}\n{fu.subject}")
            row.addWidget(name_lbl)

            subj_text = fu.subject[:18] + "…" if len(fu.subject) > 18 else fu.subject
            subj = QLabel(subj_text)
            subj.setStyleSheet(f"color: {_MUTED}; font-size: 11px; background: transparent;")
            row.addWidget(subj, stretch=1)

            if fu.status == FollowUpStatus.IN_PROGRESS.value:
                doing = QLabel("진행 중")
                doing.setStyleSheet("color: #2F5D8A; font-size: 11px; font-weight: bold; background: transparent;")
                row.addWidget(doing)

            delta = (fu.due_date - today).days
            if delta < 0:
                badge = _badge(f"D+{-delta}", _OVERDUE)
            elif delta == 0:
                badge = _badge("오늘", _TODAY)
            else:
                badge = _badge(f"D-{delta}", _MUTED)
            row.addWidget(badge)

            more_btn = QPushButton("···")
            more_btn.setFixedSize(28, 22)
            more_btn.setStyleSheet("background: transparent; color: #888; border: none; font-size: 14px;")
            more_btn.setCursor(Qt.PointingHandCursor)
            more_btn.setToolTip("상태 · 날짜 바꾸기")
            more_btn.clicked.connect(lambda _, f=fu, btn=more_btn: self._show_menu(f, btn))
            row.addWidget(more_btn)

            wrapper = QWidget()
            wrapper.setLayout(row)
            self._layout.addWidget(wrapper)

        if extra > 0:
            more = QLabel(f"외 {extra}건 더 있어요")
            more.setStyleSheet(f"color: {_MUTED}; font-size: 11px; background: transparent;")
            more.setAlignment(Qt.AlignRight)
            self._layout.addWidget(more)

    def _show_menu(self, fu, btn: QPushButton):
        menu = QMenu(self)
        if fu.status == FollowUpStatus.IN_PROGRESS.value:
            menu.addAction("회신 대기로 되돌리기").triggered.connect(
                lambda: self._set_status(fu.id, FollowUpStatus.WAITING))
        else:
            menu.addAction("진행 중으로 변경").triggered.connect(
                lambda: self._set_status(fu.id, FollowUpStatus.IN_PROGRESS))
        menu.addAction("완료").triggered.connect(
            lambda: self._set_status(fu.id, FollowUpStatus.DONE))
        menu.addAction("날짜 바꾸기…").triggered.connect(lambda: self._change_due(fu))
        menu.addSeparator()
        menu.addAction("삭제").triggered.connect(
            lambda: self._delete(fu.id))
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _change_due(self, fu):
        """달력에서 다음 할 일 날짜를 고른다."""
        dlg = QDialog(self)
        dlg.setWindowTitle("다음 할 일 날짜")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"{fu.contact_name or fu.to_email} — {fu.subject}"))
        edit = QDateEdit(QDate(fu.due_date.year, fu.due_date.month, fu.due_date.day))
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("yyyy-MM-dd")
        lay.addWidget(edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        if dlg.exec() == QDialog.Accepted:
            d = edit.date()
            followup_service.set_due(fu.id, date(d.year(), d.month(), d.day()))
            self.refresh()

    def _set_status(self, followup_id: int, status: FollowUpStatus):
        followup_service.set_status(followup_id, status)
        self.refresh()
        self.refreshed.emit()

    def _delete(self, followup_id: int):
        followup_service.delete(followup_id)
        self.refresh()
        self.refreshed.emit()
