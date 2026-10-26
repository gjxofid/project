from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTextEdit, QLabel, QComboBox, QFrame
)
from services.document_service import get_all_documents
from gui.workers import SummaryWorker
from gui.animated_progress import ShimmerLine, CountUpLabel


class SummaryWidget(QWidget):
    def __init__(self):
        super().__init__()
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # 헤더
        title = QLabel("문서 요약")
        title.setObjectName("section_title")
        layout.addWidget(title)

        hint = QLabel("문서 전체를 로컬 AI가 자동으로 요약합니다.")
        hint.setObjectName("hint_label")
        layout.addWidget(hint)

        # 문서 선택 + 실행 버튼 행
        control_row = QHBoxLayout()
        control_row.setSpacing(8)

        self.doc_combo = QComboBox()
        self.doc_combo.setFixedHeight(36)
        self.refresh_docs()

        self.summarize_btn = QPushButton("요약 시작")
        self.summarize_btn.setFixedHeight(36)
        self.summarize_btn.clicked.connect(self._do_summary)

        # 캐시 무시 재생성 버튼
        self.regen_btn = QPushButton("↺ 재생성")
        self.regen_btn.setFixedHeight(36)
        self.regen_btn.setFixedWidth(84)
        self.regen_btn.setToolTip("캐시를 무시하고 새로 요약합니다")
        self.regen_btn.clicked.connect(self._do_regen)

        control_row.addWidget(self.doc_combo, stretch=1)
        control_row.addWidget(self.summarize_btn)
        control_row.addWidget(self.regen_btn)
        layout.addLayout(control_row)

        # 진행 상태 행 — 라벨 + 토큰 카운트업 + 쉬머 라인
        progress_row = QHBoxLayout()
        progress_row.setSpacing(8)
        self.progress_label = QLabel("")
        self.progress_label.setObjectName("hint_label")
        progress_row.addWidget(self.progress_label, stretch=1)
        # 스트리밍 동안 토큰 수가 부드럽게 카운트업
        self.token_counter = CountUpLabel(self, suffix=" tok", duration_ms=180)
        self.token_counter.setFixedWidth(86)
        self.token_counter.setStyleSheet(
            "color: #7A5534; font-size: 11px; font-weight: bold; background: transparent;"
        )
        progress_row.addWidget(self.token_counter)
        layout.addLayout(progress_row)
        # 쉬머 — 스트리밍 활성도 표시
        self.shimmer = ShimmerLine(self)
        layout.addWidget(self.shimmer)
        self._token_count = 0

        # 구분선
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #E0D4C2; max-height: 1px; border: none;")
        layout.addWidget(line)

        # 요약 결과 영역
        self.summary_area = QTextEdit()
        self.summary_area.setReadOnly(True)
        self.summary_area.setPlaceholderText("요약 결과가 여기에 표시됩니다.")
        layout.addWidget(self.summary_area, stretch=1)

    # ──────────────────────────────────────────────────────────────────────────

    def refresh_docs(self, *args):
        """처리가 끝난 문서만 목록에. 다시 불러와도 고르던 문서는 유지."""
        keep = self.doc_combo.currentData()
        self.doc_combo.clear()
        ready = [d for d in get_all_documents() if d.status == "READY"]
        has_docs = bool(ready)
        if not has_docs:
            self.doc_combo.addItem("요약할 문서가 없어요 — 문서를 올리고 처리가 끝나면 여기에 나타나요", None)
        for doc in ready:
            name = doc.filename if len(doc.filename) <= 30 else doc.filename[:28] + "…"
            self.doc_combo.addItem(name, doc.id)
        if keep is not None and (i := self.doc_combo.findData(keep)) >= 0:
            self.doc_combo.setCurrentIndex(i)
        if hasattr(self, "summarize_btn"):          # 첫 호출은 버튼 생성 전
            self.summarize_btn.setEnabled(has_docs)
            self.regen_btn.setEnabled(has_docs)

    def showEvent(self, event):
        # 탭을 열 때마다 최신 목록 — 다른 화면에서 올리거나 다시 처리한 문서도 바로 보이게
        super().showEvent(event)
        if not (getattr(self, "_worker", None) and self._worker.isRunning()):
            self.refresh_docs()

    # ──────────────────────────────────────────────────────────────────────────

    def _do_summary(self):
        self._start_worker(force=False)

    def _do_regen(self):
        self._start_worker(force=True)

    def _start_worker(self, force: bool = False):
        doc_id = self.doc_combo.currentData()
        if doc_id is None:
            return

        # 이미 실행 중이면 중복 방지
        if hasattr(self, "_worker") and self._worker is not None and self._worker.isRunning():
            return

        self.summarize_btn.setEnabled(False)
        self.regen_btn.setEnabled(False)
        self.summary_area.clear()
        self.progress_label.setText(
            "재생성 중..." if force else "요약 중... (첫 토큰이 곧 나타납니다)"
        )
        self._token_count = 0
        self.token_counter.reset(suffix=" tok")
        self.shimmer.start()

        self._worker = SummaryWorker(doc_id, force=force)
        self._worker.token_received.connect(self._on_token)
        self._worker.summary_ready.connect(self._on_summary)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    # ── 슬롯 ──────────────────────────────────────────────────────────────────

    def _on_token(self, token: str):
        """토큰이 도착할 때마다 텍스트 영역에 덧붙이고, 카운터를 카운트업"""
        cursor = self.summary_area.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(token)
        self.summary_area.setTextCursor(cursor)
        self.summary_area.ensureCursorVisible()
        self._token_count += 1
        # 매 토큰마다 카운터 갱신 — 시각적으로는 부드럽게 보간
        self.token_counter.set_value(self._token_count)

    def _on_summary(self, schema):
        self.shimmer.stop()
        self.summarize_btn.setEnabled(True)
        self.regen_btn.setEnabled(True)
        elapsed = schema.processing_time
        cached  = elapsed == 0.0 or elapsed < 0.05  # 캐시 히트 판별
        if cached:
            status = f"캐시 반환  —  {schema.chunk_count}청크"
        else:
            status = f"완료  —  {schema.chunk_count}청크  ·  {elapsed:.1f}초"
        self.progress_label.setText(status)
        self._worker = None

    def _on_error(self, message: str):
        self.shimmer.stop()
        self.summarize_btn.setEnabled(True)
        self.regen_btn.setEnabled(True)
        self.progress_label.setText(f"오류: {message}")
        self._worker = None
