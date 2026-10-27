"""PLAN_15 M3 — 대시보드 '회신 기다리는 메일' 카드."""
from datetime import date

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMenu,
)
from PySide6.QtCore import Qt, Signal

from models import FollowUpStatus
from services import followup_service

_OVERDUE = "#B4442E"
_TODAY   = "#C28A2C"
_MUTED   = "#6B5E55"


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

    refreshed = Signal()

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

        items = followup_service.list_open(limit=5)
        if not items:
            empty = QLabel("회신 기다리는 메일이 없어요")
            empty.setStyleSheet(f"color: {_MUTED}; font-size: 12px; background: transparent;")
            empty.setAlignment(Qt.AlignCenter)
            self._layout.addWidget(empty)
            return

        today = date.today()
        for fu in items:
            row = QHBoxLayout()
            row.setSpacing(6)

            name_lbl = QLabel(fu.to_email)
            name_lbl.setStyleSheet("font-size: 12px; background: transparent;")
            name_lbl.setMaximumWidth(120)
            name_lbl.setToolTip(fu.subject)
            row.addWidget(name_lbl)

            subj_text = fu.subject[:18] + "…" if len(fu.subject) > 18 else fu.subject
            subj = QLabel(subj_text)
            subj.setStyleSheet(f"color: {_MUTED}; font-size: 11px; background: transparent;")
            row.addWidget(subj, stretch=1)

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
            more_btn.clicked.connect(lambda _, fid=fu.id, btn=more_btn: self._show_menu(fid, btn))
            row.addWidget(more_btn)

            wrapper = QWidget()
            wrapper.setLayout(row)
            self._layout.addWidget(wrapper)

    def _show_menu(self, followup_id: int, btn: QPushButton):
        menu = QMenu(self)
        menu.addAction("진행 중으로 변경").triggered.connect(
            lambda: self._set_status(followup_id, FollowUpStatus.IN_PROGRESS))
        menu.addAction("완료").triggered.connect(
            lambda: self._set_status(followup_id, FollowUpStatus.DONE))
        menu.addSeparator()
        menu.addAction("삭제").triggered.connect(
            lambda: self._delete(followup_id))
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _set_status(self, followup_id: int, status: FollowUpStatus):
        followup_service.set_status(followup_id, status)
        self.refresh()
        self.refreshed.emit()

    def _delete(self, followup_id: int):
        followup_service.delete(followup_id)
        self.refresh()
        self.refreshed.emit()
