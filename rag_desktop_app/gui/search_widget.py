from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QPushButton, QLabel, QFrame, QScrollArea, QSizePolicy,
    QDialog, QTextEdit, QDialogButtonBox
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QCursor
from typing import List, Optional
from schemas import ChunkResult
from gui.workers import SearchWorker
from gui.file_selector import FileSelector
from gui.animated_progress import ShimmerLine


# ── 문서 전체 뷰어 다이얼로그 ────────────────────────────────────────────────

class DocViewerDialog(QDialog):
    """
    검색 결과 카드에서 파일명 클릭 시 열리는 문서 내용 뷰어.
    청크를 순서대로 이어 붙여 전체 텍스트를 표시합니다.
    """

    def __init__(self, doc_id: int, doc_name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"문서 뷰어 — {doc_name}")
        self.setMinimumSize(720, 560)
        self.resize(820, 660)
        self._build_ui(doc_id, doc_name)

    def _build_ui(self, doc_id: int, doc_name: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 14)
        layout.setSpacing(12)

        # 헤더 정보
        info_row = QHBoxLayout()
        name_lbl = QLabel(doc_name)
        name_lbl.setStyleSheet(
            "font-size: 13px; font-weight: bold; color: #3D3530; background: transparent;"
        )
        info_row.addWidget(name_lbl, stretch=1)
        self.chunk_info = QLabel("로딩 중…")
        self.chunk_info.setStyleSheet(
            "font-size: 11px; color: #8B7355; background: transparent;"
        )
        info_row.addWidget(self.chunk_info)
        layout.addLayout(info_row)

        # 구분선
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background: #D4C9B5; max-height: 1px; border: none;")
        layout.addWidget(line)

        # 텍스트 뷰어
        self.text_area = QTextEdit()
        self.text_area.setReadOnly(True)
        self.text_area.setStyleSheet(
            "QTextEdit { background: #FDFBF7; color: #3D3530; font-size: 13px;"
            "  border: 1px solid #EDE8DC; border-radius: 8px; padding: 12px; }"
        )
        layout.addWidget(self.text_area, stretch=1)

        btn_box = QDialogButtonBox(QDialogButtonBox.Close)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        # 청크 로드
        self._load(doc_id)

    def _load(self, doc_id: int):
        try:
            from services.document_service import get_chunks_by_document
            chunks = get_chunks_by_document(doc_id)
            if not chunks:
                self.text_area.setPlainText("청크를 찾을 수 없습니다.")
                self.chunk_info.setText("0청크")
                return

            self.chunk_info.setText(f"{len(chunks)}청크")
            parts = []
            for c in chunks:
                page_tag = f"  [p.{c['page_num']}]" if c["page_num"] else ""
                parts.append(f"── 섹션 {c['chunk_index'] + 1}{page_tag} ──\n{c['content']}")

            self.text_area.setPlainText("\n\n".join(parts))
            # 맨 위로 스크롤
            cursor = self.text_area.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            self.text_area.setTextCursor(cursor)
        except Exception as e:
            self.text_area.setPlainText(f"불러오기 오류: {e}")
            self.chunk_info.setText("오류")


# ── 검색 결과 카드 ────────────────────────────────────────────────────────────

class ResultCard(QWidget):
    """단일 검색 결과 카드 — 문서명(클릭 가능), 페이지, 내용 미리보기"""

    open_doc = Signal(int, str)   # (doc_id, doc_name)

    def __init__(self, rank: int, chunk: ChunkResult, doc_id: int, doc_name: str, parent=None):
        super().__init__(parent)
        self._doc_id   = doc_id
        self._doc_name = doc_name
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setObjectName("result_card")
        self.setStyleSheet(
            "QWidget#result_card { background: #F5F0E8; border-radius: 12px;"
            "  border: 1px solid #D4C9B5; }"
            "QWidget#result_card:hover { background: #EDE8DC;"
            "  border-color: #8B7355; }"
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(8)

        # ── 상단 행: 순위 배지 · 타입 배지 · 파일명(버튼) · 페이지 ──
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        # 순위 배지
        rank_badge = QLabel(f"#{rank}")
        rank_badge.setFixedSize(30, 24)
        rank_badge.setAlignment(Qt.AlignCenter)
        rank_badge.setStyleSheet(
            "background: #EDE8DC; color: #8B7355; border-radius: 6px;"
            "font-size: 11px; font-weight: bold; border: 1px solid #D4C9B5;"
        )
        top_row.addWidget(rank_badge)

        # 파일 타입 배지
        ext = doc_name.rsplit(".", 1)[-1].upper() if "." in doc_name else "FILE"
        type_badge = QLabel(ext[:4])
        type_badge.setFixedSize(34, 24)
        type_badge.setAlignment(Qt.AlignCenter)
        type_badge.setStyleSheet(
            "background: #EDE8DC; color: #5B6EAE; border-radius: 5px;"
            "font-size: 9px; font-weight: bold; border: 1px solid #D4C9B5;"
        )
        top_row.addWidget(type_badge)

        # 파일명 — 클릭 가능한 버튼 스타일 레이블
        display_name = doc_name if len(doc_name) <= 45 else doc_name[:43] + "…"
        self.doc_btn = QPushButton(display_name)
        self.doc_btn.setFlat(True)
        self.doc_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.doc_btn.setToolTip(f"클릭하여 문서 내용 보기: {doc_name}")
        self.doc_btn.setStyleSheet(
            "QPushButton { color: #3D3530; font-size: 12px; font-weight: bold;"
            "  background: transparent; border: none; text-align: left;"
            "  text-decoration: underline; padding: 0; }"
            "QPushButton:hover { color: #8B7355; }"
        )
        self.doc_btn.clicked.connect(lambda: self.open_doc.emit(self._doc_id, self._doc_name))
        top_row.addWidget(self.doc_btn, stretch=1)

        # 페이지 번호
        if chunk.page_num:
            page_lbl = QLabel(f"p.{chunk.page_num}")
            page_lbl.setStyleSheet(
                "color: #9A8E84; font-size: 11px; background: transparent;"
            )
            top_row.addWidget(page_lbl)

        outer.addLayout(top_row)

        # ── 내용 미리보기 ──
        preview = chunk.content.replace("\n", " ").strip()
        if len(preview) > 300:
            preview = preview[:300] + "…"

        content_lbl = QLabel(preview)
        content_lbl.setWordWrap(True)
        content_lbl.setStyleSheet(
            "color: #6B5E50; font-size: 12px; line-height: 1.5; background: transparent;"
        )
        outer.addWidget(content_lbl)


# ── 메인 검색 위젯 ────────────────────────────────────────────────────────────

class SearchWidget(QWidget):
    results_ready = Signal(list)

    def __init__(self):
        super().__init__()
        self._doc_name_cache: dict[int, str] = {}
        self._selected_doc_ids: Optional[List[int]] = None  # None = 전체
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        # ── 헤더 ──
        title = QLabel("문서 검색")
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #3D3530; background: transparent;"
        )
        layout.addWidget(title)

        hint = QLabel("질문이나 키워드를 입력하면 관련 문서 내용을 찾아드립니다 (BM25 + FAISS 하이브리드)")
        hint.setStyleSheet("color: #9A8E84; font-size: 13px; background: transparent;")
        layout.addWidget(hint)

        # ── 파일 선택기 ──
        file_sel_wrap = QWidget()
        file_sel_wrap.setMinimumHeight(96)
        file_sel_wrap.setStyleSheet(
            "background: #F5F0E8; border-radius: 12px; border: 1px solid #D4C9B5;"
        )
        file_sel_inner = QVBoxLayout(file_sel_wrap)
        file_sel_inner.setContentsMargins(18, 14, 18, 14)
        file_sel_inner.setSpacing(10)

        filter_label = QLabel("🔍 검색 범위")
        filter_label.setStyleSheet("color: #8B7355; font-size: 13px; font-weight: bold; background: transparent;")
        file_sel_inner.addWidget(filter_label)

        self._file_selector = FileSelector(dark=False)
        self._file_selector.setMinimumHeight(44)
        self._file_selector.selection_changed.connect(self._on_file_selection_changed)
        file_sel_inner.addWidget(self._file_selector)
        layout.addWidget(file_sel_wrap)

        # 구분선
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background: #D4C9B5; max-height: 1px; border: none;")
        layout.addWidget(line)

        # ── 검색 입력창 ──
        input_row = QHBoxLayout()
        input_row.setSpacing(10)

        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("검색어를 입력하세요 (예: 계약 해지 조건)")
        self.query_input.setFixedHeight(48)
        self.query_input.setStyleSheet(
            "QLineEdit { background: #FDFBF7; border: 1px solid #D4C9B5; border-radius: 12px;"
            "  padding: 0 16px; color: #3D3530; font-size: 14px; }"
            "QLineEdit:focus { border-color: #8B7355; background: #FDFBF7; }"
        )
        self.query_input.returnPressed.connect(self._do_search)
        input_row.addWidget(self.query_input, stretch=1)

        self.search_btn = QPushButton("검색")
        self.search_btn.setFixedSize(96, 48)
        self.search_btn.setCursor(Qt.PointingHandCursor)
        self.search_btn.setStyleSheet(
            "QPushButton { background: #8B7355; color: #FDFBF7; border-radius: 12px;"
            "  font-size: 14px; font-weight: bold; border: none; }"
            "QPushButton:hover { background: #7A6245; }"
            "QPushButton:disabled { background: #D4C9B5; color: #9A8E84; }"
        )
        self.search_btn.clicked.connect(self._do_search)
        input_row.addWidget(self.search_btn)
        layout.addLayout(input_row)

        # ── 상태 메시지 + 인라인 쉬머 라인 ──
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            "color: #9A8E84; font-size: 12px; background: transparent;"
        )
        layout.addWidget(self.status_lbl)

        # 검색 중 표시용 인라인 쉬머 — 부드럽게 흐르는 띠
        self.shimmer = ShimmerLine(self)
        layout.addWidget(self.shimmer)

        # ── 결과 스크롤 영역 ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self._results_container = QWidget()
        self._results_container.setStyleSheet("background: transparent;")
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setContentsMargins(0, 0, 0, 0)
        self._results_layout.setSpacing(10)
        self._results_layout.addStretch()

        scroll.setWidget(self._results_container)
        layout.addWidget(scroll, stretch=1)

    # ── 파일 선택 변경 ────────────────────────────────────────────────────────

    def _on_file_selection_changed(self, ids: List[int]):
        self._selected_doc_ids = ids if ids else None
        if ids:
            self.status_lbl.setText(f"📂 {len(ids)}개 파일 내에서 검색")
        else:
            self.status_lbl.setText("")

    def refresh_files(self):
        """문서 목록이 변경됐을 때 외부에서 호출."""
        self._file_selector.refresh()

    # ── 검색 실행 ──────────────────────────────────────────────────────────────

    def _do_search(self):
        query = self.query_input.text().strip()
        if not query:
            return

        if hasattr(self, "_worker") and self._worker is not None and self._worker.isRunning():
            return

        self._clear_results()
        self.status_lbl.setText("검색 중…")
        self.shimmer.start()
        self.search_btn.setEnabled(False)
        self.query_input.setEnabled(False)

        self._worker = SearchWorker(query, doc_ids=self._selected_doc_ids)
        self._worker.results_ready.connect(self._on_results)
        self._worker.start()

    def _on_results(self, results: List[ChunkResult]):
        self.shimmer.stop()
        self.search_btn.setEnabled(True)
        self.query_input.setEnabled(True)
        self._clear_results()

        if not results:
            self.status_lbl.setText("관련 내용을 찾지 못했습니다.")
            return

        self.status_lbl.setText(f"총 {len(results)}개 결과")

        for rank, chunk in enumerate(results, start=1):
            doc_name = self._get_doc_name(chunk.document_id)
            card = ResultCard(rank, chunk, chunk.document_id, doc_name)
            card.open_doc.connect(self._open_viewer)
            self._results_layout.insertWidget(rank - 1, card)

        self.results_ready.emit(results)

    def _open_viewer(self, doc_id: int, doc_name: str):
        dlg = DocViewerDialog(doc_id, doc_name, parent=self)
        dlg.exec()

    def _clear_results(self):
        while self._results_layout.count() > 1:
            item = self._results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _get_doc_name(self, doc_id: int) -> str:
        if doc_id in self._doc_name_cache:
            return self._doc_name_cache[doc_id]
        try:
            from services.document_service import get_document
            doc = get_document(doc_id)
            self._doc_name_cache[doc_id] = doc.filename
            return doc.filename
        except Exception:
            return f"문서 #{doc_id}"
