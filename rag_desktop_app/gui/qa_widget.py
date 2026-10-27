"""Q&A — 메신저처럼 대화형으로 묻고 답한다.

내 질문은 오른쪽 말풍선, AI 답변은 왼쪽 말풍선. 답변은 생성되는 대로 채워지고
끝나면 마크다운으로 다시 그린 뒤 아래에 출처(파일 · 쪽)를 붙인다.
"""
from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from gui.candidate_dialog import CandidateDialog
from gui.file_selector import FileSelector
from gui.workers import DisambiguateWorker, RAGWorker

_BUBBLE_RATIO = 0.74            # 말풍선 최대 너비 = 대화창 너비의 74%

_STYLE = {
    "me":  "background: #7A5534; color: #FFFFFF; border-radius: 16px; border-bottom-right-radius: 4px;",
    "ai":  "background: #FFFCF7; color: #2B231F; border: 1px solid #E6DCCD;"
           "border-radius: 16px; border-bottom-left-radius: 4px;",
    "err": "background: #F6E3DC; color: #8E3A26; border: 1px solid #EBC9BD;"
           "border-radius: 16px; border-bottom-left-radius: 4px;",
}


_TEXT = {"me": "#FFFFFF", "ai": "#2B231F", "err": "#8E3A26"}
_MUTED = "#7D6F65"


def _text_width(label: QLabel, px: int) -> int:
    """가장 긴 줄의 폭. 스타일시트 글꼴 크기는 그려지기 전엔 반영 안 되므로 px 로 직접 잰다."""
    font = QFont(label.font())
    font.setPixelSize(px)
    fm = QFontMetrics(font)
    return max((fm.horizontalAdvance(line) for line in label.text().splitlines()), default=0) + 6


class _Bubble(QFrame):
    """말풍선 하나. who = me | ai | err"""

    def __init__(self, text: str, who: str):
        super().__init__()
        self.setObjectName("bubble")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.label)
        self.set_kind(who)

    def refit(self, max_w: int):
        """글 길이에 맞춰 폭을 정한다 — 줄바꿈 QLabel 은 레이아웃에서 필요 이상으로 좁아진다."""
        inner = max_w - 28                                   # 좌우 여백 14 + 14
        self.label.setMinimumWidth(min(_text_width(self.label, 14), inner))
        self.setMaximumWidth(max_w)

    def set_kind(self, who: str, muted: bool = False):
        """말풍선 모양·글자색. muted = 흐린 글자 ('준비하고 있어요…' 같은 안내)."""
        self.setStyleSheet(f"QFrame#bubble {{ {_STYLE[who]} }}")
        self.label.setStyleSheet(
            f"background: transparent; border: none; font-size: 14px; color: {_MUTED if muted else _TEXT[who]};")


class QAWidget(QWidget):
    answer_ready = Signal(list)

    def __init__(self):
        super().__init__()
        self._selected_doc_ids: Optional[List[int]] = None  # None = 전체
        self._worker = None
        self._disambiguator = None
        self._bubbles: List[_Bubble] = []
        self._ai_bubble: Optional[_Bubble] = None   # 지금 답변 중인 말풍선
        self._ai_text = ""
        self._history: List[tuple] = []            # 이어서 묻기용 [(질문, 답변)] — 새 대화에서 비움
        self._current_question = ""
        self._setup_ui()

    # ── 화면 ────────────────────────────────────────────────────────────────

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("질의응답")
        title.setObjectName("section_title")
        header.addWidget(title)
        header.addStretch()
        self.new_chat_btn = QPushButton("＋  새 대화")
        self.new_chat_btn.setFixedHeight(30)
        self.new_chat_btn.setToolTip("지금 대화를 지우고 새 주제로 시작합니다 (⌘N)")
        self.new_chat_btn.setCursor(Qt.PointingHandCursor)
        self.new_chat_btn.setShortcut("Ctrl+N")
        self.new_chat_btn.setStyleSheet(
            "QPushButton { background: #FAF5EC; color: #6B5E55; border: 1px solid #E0D4C2;"
            "border-radius: 15px; font-size: 12px; padding: 0px 14px; }"
            "QPushButton:hover { background: #EFE2CF; }"
            "QPushButton:focus { border: 2px solid #7A5534; }"
            "QPushButton:disabled { color: #B5A99E; background: transparent; }"
        )
        self.new_chat_btn.clicked.connect(self.new_conversation)
        self.new_chat_btn.setEnabled(False)
        header.addWidget(self.new_chat_btn)
        layout.addLayout(header)

        # 질의 범위 (파일 선택)
        file_sel_wrap = QWidget()
        file_sel_wrap.setObjectName("scope_box")
        file_sel_wrap.setAttribute(Qt.WA_StyledBackground, True)
        file_sel_inner = QVBoxLayout(file_sel_wrap)
        file_sel_inner.setContentsMargins(12, 8, 12, 8)
        file_sel_inner.setSpacing(4)
        self._scope_lbl = QLabel("📂 질의 범위 — 파일을 고르면 그 파일 안에서만 답해요 (안 고르면 전체 문서)")
        self._scope_lbl.setStyleSheet("color: #7D6F65; font-size: 11px; background: transparent;")
        file_sel_inner.addWidget(self._scope_lbl)
        self._file_selector = FileSelector(dark=True)
        self._file_selector.selection_changed.connect(self._on_file_selection_changed)
        file_sel_inner.addWidget(self._file_selector)
        layout.addWidget(file_sel_wrap)

        # 대화창
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._make_chat()
        # 새 메시지·글자가 늘면 맨 아래로
        self._scroll.verticalScrollBar().rangeChanged.connect(
            lambda _lo, hi: self._scroll.verticalScrollBar().setValue(hi))
        layout.addWidget(self._scroll, stretch=1)

        # 입력창
        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.question_input = QLineEdit()
        self.question_input.setPlaceholderText("메시지를 입력하세요…  (Enter 로 보내기)")
        self.question_input.setFixedHeight(42)
        self.question_input.setStyleSheet("QLineEdit { border-radius: 21px; padding: 0 16px; }")
        self.question_input.returnPressed.connect(self._do_qa)
        self.ask_btn = QPushButton("보내기")
        self.ask_btn.setFixedSize(84, 42)
        self.ask_btn.setStyleSheet("QPushButton { border-radius: 21px; }")
        self.ask_btn.setCursor(Qt.PointingHandCursor)
        self.ask_btn.clicked.connect(self._do_qa)
        input_row.addWidget(self.question_input)
        input_row.addWidget(self.ask_btn)
        layout.addLayout(input_row)

    def _make_chat(self):
        """빈 대화창 — 처음과 새 대화 때. 이전 말풍선은 이전 컨테이너와 함께 지워진다."""
        chat = QWidget()
        chat.setStyleSheet("background: transparent;")
        self._chat = QVBoxLayout(chat)
        self._chat.setContentsMargins(4, 4, 4, 4)
        self._chat.setSpacing(10)
        self._empty = QLabel("내 문서에 대해 무엇이든 물어보세요.\n예) “운영체제 교착 상태 조건이 뭐였지?”")
        self._empty.setAlignment(Qt.AlignCenter)
        self._empty.setStyleSheet("color: #7D6F65; font-size: 13px; background: transparent; padding: 40px 0;")
        self._chat.addWidget(self._empty)
        self._chat.addStretch()
        self._scroll.setWidget(chat)
        self._bubbles = []

    def new_conversation(self):
        """대화와 맥락을 비우고 새 주제로 시작한다."""
        if self._worker is not None and self._worker.isRunning():
            return
        self._history = []
        self._ai_bubble = None
        self._make_chat()
        self._update_placeholder()
        self.new_chat_btn.setEnabled(False)
        self.question_input.setFocus()

    def _update_placeholder(self):
        self.question_input.setPlaceholderText(
            "이어서 물어보세요…  (Enter 로 보내기)" if self._history
            else "메시지를 입력하세요…  (Enter 로 보내기)")

    # ── 말풍선 ──────────────────────────────────────────────────────────────

    def _bubble_width(self) -> int:
        # 스크롤바 폭을 늘 뺀다 — 대화가 길어져 스크롤바가 생겨도 말풍선 폭이 흔들리지 않게
        bar = self._scroll.verticalScrollBar().sizeHint().width()
        return max(240, int((self._scroll.width() - bar - 8) * _BUBBLE_RATIO))

    def _add_row(self, widget: QWidget, align_right: bool):
        """말풍선(또는 출처 줄)을 한 줄로 붙인다. 오른쪽 = 내 메시지."""
        self._empty.hide()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if align_right:
            row.addStretch()
        row.addWidget(widget)
        if not align_right:
            row.addStretch()
        self._chat.insertLayout(self._chat.count() - 1, row)   # 맨 아래 stretch 앞

    def _add_bubble(self, text: str, who: str) -> _Bubble:
        b = _Bubble(text, who)
        b.refit(self._bubble_width())
        self._bubbles.append(b)
        self._add_row(b, align_right=(who == "me"))
        return b

    def _add_note(self, text: str, align_right: bool = False):
        """작은 회색 안내 줄 (출처 · 질문 해석)."""
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setMaximumWidth(self._bubble_width())
        lbl.setMinimumWidth(min(_text_width(lbl, 11) + 12, self._bubble_width()))
        lbl.setStyleSheet("color: #7D6F65; font-size: 11px; background: transparent; padding: 0 6px;")
        self._add_row(lbl, align_right)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self._bubble_width()
        for b in self._bubbles:
            b.refit(w)

    def _set_busy(self, busy: bool):
        self.ask_btn.setEnabled(not busy)
        self.question_input.setEnabled(not busy)
        self.new_chat_btn.setEnabled(not busy and bool(self._bubbles))
        if not busy:
            self._update_placeholder()
            self.question_input.setFocus()

    # ── 파일 선택 ───────────────────────────────────────────────────────────

    def _on_file_selection_changed(self, ids: List[int]):
        self._selected_doc_ids = ids if ids else None
        self._scope_lbl.setText(
            f"📂 질의 범위 — ✅ 고른 파일 {len(ids)}개 안에서만 답해요" if ids
            else "📂 질의 범위 — 파일을 고르면 그 파일 안에서만 답해요 (안 고르면 전체 문서)")

    def refresh_files(self):
        """문서 목록이 변경됐을 때 외부에서 호출."""
        self._file_selector.refresh()

    # ── 질의 실행 ───────────────────────────────────────────────────────────

    def ask(self, question: str):
        """외부(대시보드 질문창)에서 질문을 넣고 바로 실행 — 홈에서 묻는 건 새 주제라 새 대화로."""
        self.new_conversation()
        self.question_input.setText(question)
        self._do_qa()

    def _do_qa(self):
        question = self.question_input.text().strip()
        if not question:
            return
        if self._worker is not None and self._worker.isRunning():
            return
        if self._disambiguator is not None and self._disambiguator.isRunning():
            return

        self.question_input.clear()
        self._add_bubble(question, "me")
        self._set_busy(True)

        # PLAN_08 — 반문 엔진 발동 조건 확인. 대화가 이어지는 중엔 끔 —
        # 후속 질문은 대부분 짧아(“그럼 예방은?”) 팝업이 대화를 끊고, 맥락은 이전 대화가 준다
        try:
            from core.disambiguator import should_offer
            offer = not self._history and should_offer(question)
        except Exception:
            offer = False
        if not offer:
            self._start_rag(question, original_for_log=None)
            return

        # 발동 — 후보 생성 (LLM 1-pass)
        self._ai_bubble = self._add_bubble("질문을 어떻게 이해하면 좋을지 살펴보는 중…", "ai")
        self._ai_bubble.set_kind("ai", muted=True)
        self._pending_question = question
        self._disambiguator = DisambiguateWorker(question)
        self._disambiguator.candidates_ready.connect(self._on_candidates)
        self._disambiguator.start()

    def _on_candidates(self, candidates: List[str]):
        """후보가 생성되면 카드 다이얼로그를 띄움. 후보 부족 시 원본으로 진행."""
        question = getattr(self, "_pending_question", "")
        self._disambiguator = None

        if not candidates or len(candidates) < 2:
            self._start_rag(question, original_for_log=None)
            return

        dlg = CandidateDialog(question, candidates, parent=self)
        if dlg.exec() != QDialog.Accepted:
            self._start_rag(question, original_for_log=None)     # 취소 → 원본 그대로
            return

        chosen_index, final_q = dlg.result_tuple()
        try:
            from services.disambiguation_service import log_choice
            log_choice(original_query=question, candidates=candidates,
                       chosen_index=chosen_index, final_query=final_q)
        except Exception:
            pass     # 로깅 실패해도 본 흐름 유지
        self._start_rag(final_q, original_for_log=question if final_q != question else None)

    def _start_rag(self, final_question: str, original_for_log: Optional[str]):
        if original_for_log:
            self._add_note(f"“{final_question}” (으)로 이해하고 답할게요")
        if self._ai_bubble is None:
            self._ai_bubble = self._add_bubble("", "ai")
        self._ai_bubble.label.setTextFormat(Qt.PlainText)
        self._ai_bubble.label.setText("답변을 준비하고 있어요…")
        self._ai_bubble.set_kind("ai", muted=True)
        self._ai_bubble.refit(self._bubble_width())
        self._ai_text = ""
        self._current_question = final_question

        self._worker = RAGWorker(final_question, doc_ids=self._selected_doc_ids, history=self._history)
        self._worker.token_received.connect(self._on_token)
        self._worker.answer_ready.connect(self._on_answer)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_token(self, token: str):
        # 생성 중에는 글자를 그대로 이어 붙이고, 끝나면 _on_answer 가 마크다운으로 다시 그린다
        if self._ai_bubble is None:
            return
        if not self._ai_text:
            self._ai_bubble.set_kind("ai")
        self._ai_text += token
        self._ai_bubble.label.setText(self._ai_text)
        self._ai_bubble.refit(self._bubble_width())

    def _on_answer(self, answer_schema):
        if self._ai_bubble is not None:
            self._ai_bubble.set_kind("ai")
            self._ai_bubble.label.setTextFormat(Qt.MarkdownText)
            self._ai_bubble.label.setText(answer_schema.answer)
            self._ai_bubble.refit(self._bubble_width())
        sources = self._sources_text(answer_schema.sources)
        if sources:
            self._add_note(sources)
            # 근거가 있는 답만 다음 질문의 맥락으로 (오류·근거 없음은 맥락을 흐린다)
            self._history = (self._history + [(self._current_question, answer_schema.answer)])[-4:]
        else:
            self._add_note("참고한 문서가 없어요 — 질의 범위나 질문을 바꿔 보세요")
        self._ai_bubble = None
        self._worker = None
        self._set_busy(False)
        self.answer_ready.emit(answer_schema.sources)

    def _on_error(self, message: str):
        if self._ai_bubble is None:
            self._ai_bubble = self._add_bubble("", "err")
        self._ai_bubble.set_kind("err")
        self._ai_bubble.label.setTextFormat(Qt.PlainText)
        self._ai_bubble.label.setText(f"답변을 만들지 못했어요.\n{message}")
        self._ai_bubble.refit(self._bubble_width())
        self._ai_bubble = None
        self._worker = None
        self._set_busy(False)

    @staticmethod
    def _sources_text(sources) -> str:
        """출처 · 파일명 p.3, p.7 · 다른파일.pdf p.1 (문서별로 쪽을 모아 중복 제거)"""
        if not sources:
            return ""
        try:
            from services.document_service import get_all_documents
            names = {d.id: d.filename for d in get_all_documents()}
        except Exception:
            names = {}
        pages: dict = {}
        for s in sources:
            pages.setdefault(s.document_id, [])
            if s.page_num is not None and s.page_num not in pages[s.document_id]:
                pages[s.document_id].append(s.page_num)
        parts = []
        for doc_id, ps in pages.items():
            name = names.get(doc_id, f"문서 {doc_id}")
            parts.append(name + (" " + ", ".join(f"p.{p}" for p in sorted(ps)) if ps else ""))
        return "출처 · " + " · ".join(parts)
