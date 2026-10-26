from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QPushButton, QTextEdit, QLabel, QMessageBox, QFrame, QDialog
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextCursor
from typing import Optional, List
from gui.workers import RAGWorker, DisambiguateWorker
from gui.file_selector import FileSelector
from gui.candidate_dialog import CandidateDialog


class QAWidget(QWidget):
    answer_ready = Signal(list)

    def __init__(self):
        super().__init__()
        self._selected_doc_ids: Optional[List[int]] = None  # None = 전체
        self._answer_prefix = ""   # '해석 채택' 안내 — 답변 위에 유지
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # 헤더
        title = QLabel("질의응답 (RAG)")
        title.setObjectName("section_title")
        layout.addWidget(title)

        hint = QLabel("질문을 입력하면 문서를 참고해 로컬 AI가 답변합니다.")
        hint.setObjectName("hint_label")
        layout.addWidget(hint)

        # ── 파일 선택기 ──────────────────────────────────────────────────────
        file_sel_wrap = QWidget()
        file_sel_wrap.setObjectName("scope_box")
        file_sel_wrap.setAttribute(Qt.WA_StyledBackground, True)
        file_sel_inner = QVBoxLayout(file_sel_wrap)
        file_sel_inner.setContentsMargins(12, 8, 12, 8)
        file_sel_inner.setSpacing(4)

        filter_label = QLabel("📂 질의 범위 (선택한 파일 내에서만 답변)")
        filter_label.setStyleSheet("color: #7D6F65; font-size: 10px; background: transparent;")
        file_sel_inner.addWidget(filter_label)

        self._file_selector = FileSelector(dark=True)
        self._file_selector.selection_changed.connect(self._on_file_selection_changed)
        file_sel_inner.addWidget(self._file_selector)
        layout.addWidget(file_sel_wrap)

        # ── 답변 영역 ────────────────────────────────────────────────────────
        self.answer_area = QTextEdit()
        self.answer_area.setReadOnly(True)
        self.answer_area.setPlaceholderText(
            "질문을 입력하면 여기에 답변이 표시됩니다.\n\n"
            "파일을 선택하면 해당 파일 내에서만 답변합니다.\n"
            "아무것도 선택하지 않으면 전체 문서에서 검색합니다."
        )
        layout.addWidget(self.answer_area, stretch=1)

        # 구분선
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #E6DCCD; max-height: 1px; border: none;")
        layout.addWidget(line)

        # ── 입력창 (하단 고정) ────────────────────────────────────────────────
        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.question_input = QLineEdit()
        self.question_input.setPlaceholderText("질문을 입력하세요…")
        self.question_input.setFixedHeight(38)
        self.question_input.returnPressed.connect(self._do_qa)
        self.ask_btn = QPushButton("질문")
        self.ask_btn.setFixedSize(72, 38)
        self.ask_btn.clicked.connect(self._do_qa)
        input_row.addWidget(self.question_input)
        input_row.addWidget(self.ask_btn)
        layout.addLayout(input_row)

        # 범위 안내 레이블
        self._scope_lbl = QLabel("")
        self._scope_lbl.setStyleSheet(
            "color: #7D6F65; font-size: 10px; background: transparent;"
        )
        layout.addWidget(self._scope_lbl)

    # ── 파일 선택 변경 ────────────────────────────────────────────────────────

    def _on_file_selection_changed(self, ids: List[int]):
        self._selected_doc_ids = ids if ids else None
        if ids:
            self._scope_lbl.setText(f"✅ {len(ids)}개 파일 내에서만 답변")
        else:
            self._scope_lbl.setText("")

    def refresh_files(self):
        """문서 목록이 변경됐을 때 외부에서 호출."""
        self._file_selector.refresh()

    # ── 질의 실행 ────────────────────────────────────────────────────────────

    def ask(self, question: str):
        """외부(대시보드 질문창)에서 질문을 넣고 바로 실행."""
        self.question_input.setText(question)
        self._do_qa()

    def _do_qa(self):
        question = self.question_input.text().strip()
        if not question:
            return

        if hasattr(self, '_worker') and self._worker is not None and self._worker.isRunning():
            return
        if hasattr(self, '_disambiguator') and self._disambiguator is not None \
                and self._disambiguator.isRunning():
            return

        # PLAN_08 — 반문 엔진 발동 조건 확인
        try:
            from core.disambiguator import should_offer
            offer = should_offer(question)
        except Exception:
            offer = False

        if not offer:
            self._start_rag(question, original_for_log=None)
            return

        # 발동 — 후보 생성 (LLM 1-pass)
        self.ask_btn.setEnabled(False)
        self.question_input.setEnabled(False)
        self.answer_area.setPlaceholderText("질문 해석 중…")
        self.answer_area.clear()
        self._pending_question = question
        self._disambiguator = DisambiguateWorker(question)
        self._disambiguator.candidates_ready.connect(self._on_candidates)
        self._disambiguator.start()

    def _on_candidates(self, candidates: List[str]):
        """후보가 생성되면 카드 다이얼로그를 띄움. 후보 부족 시 원본으로 진행."""
        question = getattr(self, "_pending_question", "")
        self._disambiguator = None

        if not candidates or len(candidates) < 2:
            # 발동했지만 LLM 결과가 부실하면 원본으로 진행
            self._start_rag(question, original_for_log=None)
            return

        dlg = CandidateDialog(question, candidates, parent=self)
        ret = dlg.exec()
        if ret != QDialog.Accepted:
            # 취소 → 원본 그대로 진행
            self._start_rag(question, original_for_log=None)
            return

        chosen_index, final_q = dlg.result_tuple()

        # 로깅 (실패해도 본 흐름 유지)
        try:
            from services.disambiguation_service import log_choice
            log_choice(
                original_query=question,
                candidates=candidates,
                chosen_index=chosen_index,
                final_query=final_q,
            )
        except Exception:
            pass

        self._start_rag(final_q, original_for_log=question if final_q != question else None)

    def _start_rag(self, final_question: str, original_for_log: Optional[str]):
        self.ask_btn.setEnabled(False)
        self.question_input.setEnabled(False)
        self.answer_area.setPlaceholderText("관련 문서를 찾고 답변을 준비하는 중…")
        self.answer_area.clear()
        self._answer_prefix = ""
        if original_for_log:
            self._answer_prefix = (
                f"_해석 채택: **{final_question}**_\n\n_원 질문: {original_for_log}_\n\n---\n\n"
            )
            self.answer_area.setMarkdown(self._answer_prefix)
        self._worker = RAGWorker(final_question, doc_ids=self._selected_doc_ids)
        self._worker.token_received.connect(self._on_token)
        self._worker.answer_ready.connect(self._on_answer)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_token(self, token: str):
        # 생성 중에는 글자를 그대로 이어 붙이고, 끝나면 _on_answer 가 마크다운으로 다시 그린다
        self.answer_area.moveCursor(QTextCursor.End)
        self.answer_area.insertPlainText(token)

    def _on_answer(self, answer_schema):
        self.ask_btn.setEnabled(True)
        self.question_input.setEnabled(True)
        self.answer_area.setMarkdown(self._answer_prefix + answer_schema.answer)
        self.answer_ready.emit(answer_schema.sources)
        self._worker = None

    def _on_error(self, message: str):
        self.ask_btn.setEnabled(True)
        self.question_input.setEnabled(True)
        self._worker = None
        if "11434" in message or "Connection refused" in message:
            QMessageBox.warning(
                self, "Ollama 미실행",
                "Ollama가 실행되지 않았습니다.\n\n"
                "터미널에서 아래 명령어를 실행하세요:\n\n"
                "    ollama serve\n\n"
                "실행 후 다시 질문해주세요."
            )
        else:
            QMessageBox.warning(self, "오류", message)
