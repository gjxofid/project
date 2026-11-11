"""
PLAN_08 — 해석 후보 카드 다이얼로그.

3개 해석 카드 + "원본 그대로" 버튼. 사용자가 1클릭으로 final_question 확정.

선택 결과는 (chosen_index, final_query) 로 노출됨:
  chosen_index = 0..N-1  → candidates[chosen_index]
  chosen_index = None    → "원본 그대로" (original query)
  chosen_index = -1      → 사용자 취소 (다이얼로그 닫기)
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from gui.hover_fx import add_hover_lift


class _CandidateCard(QPushButton):
    """단일 후보 카드 — 클릭 가능한 박스."""

    def __init__(self, index: int, text: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._index = index
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMinimumHeight(56)
        add_hover_lift(self, pressable=True)
        self.setText(self._format_label(index, text))
        self.setStyleSheet(
            "QPushButton {"
            "  text-align: left; padding: 12px 16px;"
            "  background: #F5F7F9; color: #1C2633;"
            "  border: 1px solid #CED6DF; border-radius: 10px;"
            "  font-size: 13px;"
            "}"
            "QPushButton:hover {"
            "  background: #FFFFFF; border-color: #2F5D8A;"
            "}"
        )

    @staticmethod
    def _format_label(index: int, text: str) -> str:
        prefix = f"#{index + 1}  "
        return prefix + text


class CandidateDialog(QDialog):
    """모달 다이얼로그 — 해석 후보 카드 + 원본 그대로 + 취소."""

    def __init__(
        self,
        original_query: str,
        candidates: List[str],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._original_query = original_query
        self._candidates     = candidates
        # (chosen_index, final_query)
        self._result: Tuple[Optional[int], str] = (-1, original_query)

        self.setWindowTitle("어느 해석이 맞나요?")
        self.setModal(True)
        self.setMinimumWidth(480)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        title = QLabel("어느 해석이 맞나요?")
        title.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #1C2633; background: transparent;"
        )
        root.addWidget(title)

        sub = QLabel(f'원 질문: "{self._original_query}"')
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #2F5D8A; font-size: 11px; background: transparent;")
        root.addWidget(sub)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background: #CED6DF; max-height: 1px; border: none;")
        root.addWidget(line)

        # 후보 카드
        for idx, cand in enumerate(self._candidates[:3]):
            card = _CandidateCard(idx, cand)
            card.clicked.connect(lambda _checked=False, i=idx: self._on_pick(i))
            root.addWidget(card)

        # 원본 그대로 + 취소
        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        keep_btn = QPushButton("원본 그대로 답하기")
        keep_btn.setCursor(QCursor(Qt.PointingHandCursor))
        keep_btn.setMinimumHeight(36)
        keep_btn.setStyleSheet(
            "QPushButton { background: #F5F7F9; color: #1C2633;"
            "  border: 1px solid #CED6DF; border-radius: 8px;"
            "  font-size: 12px; padding: 6px 14px; }"
            "QPushButton:hover { background: #F5F7F9; border-color: #2F5D8A; }"
        )
        keep_btn.clicked.connect(self._on_keep_original)
        bottom.addWidget(keep_btn)

        bottom.addStretch()

        cancel_btn = QPushButton("취소")
        cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        cancel_btn.setMinimumHeight(36)
        cancel_btn.setStyleSheet(
            "QPushButton { background: transparent; color: #5F6B79;"
            "  border: none; font-size: 12px; padding: 6px 14px; }"
            "QPushButton:hover { color: #48525F; }"
        )
        cancel_btn.clicked.connect(self.reject)
        bottom.addWidget(cancel_btn)

        root.addLayout(bottom)

    # ── 선택 핸들러 ──────────────────────────────────────────────────────────

    def _on_pick(self, index: int):
        if 0 <= index < len(self._candidates):
            self._result = (index, self._candidates[index])
            self.accept()

    def _on_keep_original(self):
        self._result = (None, self._original_query)
        self.accept()

    # ── 결과 조회 ────────────────────────────────────────────────────────────

    def result_tuple(self) -> Tuple[Optional[int], str]:
        """(chosen_index, final_query). 취소 시 (-1, original)."""
        return self._result
