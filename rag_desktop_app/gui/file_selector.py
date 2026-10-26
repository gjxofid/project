"""
파일 선택기 공유 컴포넌트.
SearchWidget / QAWidget 상단에 삽입되는 가로 스크롤 파일 필터 바.

사용법:
    sel = FileSelector()
    sel.selection_changed.connect(lambda ids: ...)  # ids=[] → 전체 파일
    sel.refresh()  # DB에서 문서 목록 다시 로드
"""
from __future__ import annotations

from typing import List

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy,
)
from PySide6.QtCore import Signal, Qt


# ── 개별 파일 칩 ──────────────────────────────────────────────────────────────

_CHIP_OFF = (
    "QPushButton { background: #F5F0E8; color: #7A6E64; border: 1px solid #D4C9B5;"
    " border-radius: 16px; font-size: 13px; padding: 6px 14px; }"
    "QPushButton:hover { background: #EDE8DC; border-color: #8B7355; color: #3D3530; }"
)
_CHIP_ON = (
    "QPushButton { background: #EDE8DC; color: #8B7355; border: 1px solid #8B7355;"
    " border-radius: 16px; font-size: 13px; padding: 6px 14px; font-weight: bold; }"
    "QPushButton:hover { background: #E8DFD0; }"
)
_ALL_OFF = (
    "QPushButton { background: transparent; color: #7A6E64; border: 1px solid #D4C9B5;"
    " border-radius: 16px; font-size: 13px; padding: 6px 16px; }"
    "QPushButton:hover { background: #EDE8DC; }"
)
_ALL_ON = (
    "QPushButton { background: #8B7355; color: #FDFBF7; border: 1px solid #8B7355;"
    " border-radius: 16px; font-size: 13px; padding: 6px 16px; font-weight: bold; }"
    "QPushButton:hover { background: #7A6245; }"
)


class _FileChip(QPushButton):
    toggled_id = Signal(int, bool)   # (doc_id, checked)

    def __init__(self, doc_id: int, label: str, parent=None):
        super().__init__(label, parent)
        self.doc_id = doc_id
        self._checked = False
        self.setCheckable(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(_CHIP_OFF)
        self.clicked.connect(self._on_click)

    def _on_click(self):
        self._checked = not self._checked
        self.setStyleSheet(_CHIP_ON if self._checked else _CHIP_OFF)
        self.toggled_id.emit(self.doc_id, self._checked)

    def set_checked(self, v: bool):
        self._checked = v
        self.setStyleSheet(_CHIP_ON if v else _CHIP_OFF)


# ── 파일 선택기 위젯 ──────────────────────────────────────────────────────────

class FileSelector(QWidget):
    """
    Signals:
        selection_changed(list[int]) — 선택된 doc_id 목록.
                                       빈 리스트 = 전체 파일에서 검색.
    """
    selection_changed = Signal(list)

    def __init__(self, dark: bool = True, parent=None):
        super().__init__(parent)
        self._dark = dark
        self._chips: dict[int, _FileChip] = {}
        self._selected: set[int] = set()
        self._setup_ui()
        self.refresh()

    # ── UI 구성 ──

    def _setup_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # "전체" 버튼
        self._all_btn = QPushButton("전체 파일")
        self._all_btn.setCursor(Qt.PointingHandCursor)
        self._all_btn.setStyleSheet(_ALL_ON if self._dark else _ALL_ON)
        self._all_btn.clicked.connect(self._select_all)
        root.addWidget(self._all_btn)

        # 구분선
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("background: #D4C9B5; max-width: 1px;")
        root.addWidget(sep)

        # 스크롤 가능한 칩 영역
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumHeight(44)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self._chip_container = QWidget()
        self._chip_container.setStyleSheet("background: transparent;")
        self._chip_layout = QHBoxLayout(self._chip_container)
        self._chip_layout.setContentsMargins(0, 0, 0, 0)
        self._chip_layout.setSpacing(6)
        self._chip_layout.addStretch()

        scroll.setWidget(self._chip_container)
        root.addWidget(scroll, stretch=1)

    # ── 데이터 ──

    def refresh(self):
        """DB에서 READY 문서 목록 다시 로드 후 칩 재구성."""
        # 기존 칩 제거
        while self._chip_layout.count() > 1:
            item = self._chip_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._chips.clear()
        self._selected.clear()

        try:
            from services.document_service import get_all_documents
            from models import DocumentStatus
            docs = [d for d in get_all_documents() if d.status == DocumentStatus.READY]
        except Exception:
            docs = []

        for doc in docs:
            label = doc.filename if len(doc.filename) <= 20 else doc.filename[:18] + "…"
            chip = _FileChip(doc.id, label)
            chip.toggled_id.connect(self._on_chip_toggle)
            self._chip_layout.insertWidget(self._chip_layout.count() - 1, chip)
            self._chips[doc.id] = chip

        self._update_all_btn()

    # ── 이벤트 ──

    def _on_chip_toggle(self, doc_id: int, checked: bool):
        if checked:
            self._selected.add(doc_id)
        else:
            self._selected.discard(doc_id)
        self._update_all_btn()
        self.selection_changed.emit(self.selected_ids())

    def _select_all(self):
        """전체 해제 → 전체 파일 모드"""
        self._selected.clear()
        for chip in self._chips.values():
            chip.set_checked(False)
        self._update_all_btn()
        self.selection_changed.emit([])

    def _update_all_btn(self):
        is_all = len(self._selected) == 0
        self._all_btn.setStyleSheet(_ALL_ON if is_all else _ALL_OFF)

    # ── 공개 API ──

    def selected_ids(self) -> List[int]:
        """선택된 doc_id 목록. 빈 리스트 = 전체 파일."""
        return list(self._selected)
