from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QScrollArea, QSizePolicy, QLineEdit,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from services.document_service import get_all_documents, search_documents_by_name
from gui.contact_widget import ContactPanel


class StatCard(QWidget):
    def __init__(self, label: str, icon: str, icon_style: str, accent: str = "#7c6af7"):
        super().__init__()
        self.setObjectName("stat_card")
        self._accent = accent

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # left: text info
        left = QVBoxLayout()
        left.setSpacing(6)
        self.label_w = QLabel(label)
        self.label_w.setObjectName("stat_label")
        self.number_w = QLabel("0")
        self.number_w.setObjectName("stat_number")
        self.change_w = QLabel("")
        self.change_w.setObjectName("stat_change_pos")
        left.addWidget(self.label_w)
        left.addWidget(self.number_w)
        left.addWidget(self.change_w)
        layout.addLayout(left, stretch=1)

        # right: icon badge
        icon_box = QWidget()
        icon_box.setObjectName(icon_style)
        icon_box.setFixedSize(52, 52)
        icon_layout = QHBoxLayout(icon_box)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_lbl = QLabel(icon)
        icon_lbl.setObjectName("stat_icon_label")
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_layout.addWidget(icon_lbl)
        layout.addWidget(icon_box)

    def set_value(self, n: int, change: str = ""):
        self.number_w.setText(str(n))
        self.change_w.setText(change)


class DocItemWidget(QWidget):
    def __init__(self, filename: str, date_str: str, status: str):
        super().__init__()
        self.setObjectName("doc_item")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(12)

        # file type icon
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        icon_text = "PDF" if ext == "pdf" else "DOC" if ext in ("doc", "docx") else "TXT"
        icon = QLabel(icon_text)
        icon.setFixedSize(36, 36)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(
            "background: #EAF0F8; color: #60a5fa; font-size: 9px; font-weight: bold;"
            "border-radius: 7px; border: 1px solid #D0DFF0;"
        )
        layout.addWidget(icon)

        info = QVBoxLayout()
        info.setSpacing(2)
        display_name = filename[:42] + "…" if len(filename) > 42 else filename
        name_lbl = QLabel(display_name)
        name_lbl.setObjectName("doc_name")
        date_lbl = QLabel(date_str)
        date_lbl.setObjectName("doc_date")
        info.addWidget(name_lbl)
        info.addWidget(date_lbl)
        layout.addLayout(info, stretch=1)

        badge_map = {
            "READY":      ("완료",    "badge_indexed"),
            "PROCESSING": ("처리 중", "badge_processing"),
            "FAILED":     ("실패",    "badge_failed"),
            "UPLOADED":   ("대기 중", "badge_processing"),
        }
        badge_text, badge_style = badge_map.get(status, ("Unknown", "badge_failed"))
        badge = QLabel(badge_text)
        badge.setObjectName(badge_style)
        layout.addWidget(badge)


class _PipelineRow(QWidget):
    def __init__(self, label: str, color: str):
        super().__init__()
        self.setFixedHeight(32)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(
            f"background-color: {color}; border-radius: 4px;"
            "min-width: 8px; min-height: 8px; max-width: 8px; max-height: 8px;"
        )
        layout.addWidget(dot)

        lbl = QLabel(label)
        lbl.setStyleSheet("color: #7A6E64; background: transparent; font-size: 13px;")
        layout.addWidget(lbl, stretch=1)

        self.count_lbl = QLabel("0")
        self.count_lbl.setStyleSheet(
            "color: #3D3530; background: #EDE8DC; border-radius: 10px;"
            "border: 1px solid #D4C9B5; padding: 1px 8px; font-size: 12px; font-weight: bold;"
        )
        layout.addWidget(self.count_lbl)

    def set_count(self, n: int):
        self.count_lbl.setText(str(n))


class DashboardWidget(QWidget):
    go_upload  = Signal()
    go_search  = Signal()
    go_summary = Signal()
    go_new_file = Signal()

    def __init__(self):
        super().__init__()
        self._setup_ui()

    def _setup_ui(self):
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll, stretch=1)

        # ── 오른쪽: 주요 연락처 (PLAN_14) ──
        side = QWidget()
        side.setFixedWidth(300)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 32, 32, 32)
        self.contact_panel = ContactPanel()
        side_layout.addWidget(self.contact_panel)
        outer.addWidget(side)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(24)

        # ── Welcome banner ──
        layout.addWidget(self._make_welcome_banner())

        # ── 파일명 검색 바 ──
        layout.addWidget(self._make_search_card())

        # ── 검색 결과 카드 (숨김 상태로 시작) ──
        self._search_results_card = self._make_search_results_card()
        self._search_results_card.setVisible(False)
        layout.addWidget(self._search_results_card)

        # ── Stat cards ──
        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)

        self.card_total   = StatCard("전체 문서",    "📄", "stat_icon_blue",   "#60a5fa")
        self.card_indexed = StatCard("인덱싱 완료", "✓",  "stat_icon_green",  "#4ade80")
        self.card_pending = StatCard("처리 대기",   "⏳", "stat_icon_yellow", "#facc15")
        self.card_failed  = StatCard("실패",        "✕",  "stat_icon_red",    "#f87171")

        for card in [self.card_total, self.card_indexed, self.card_pending, self.card_failed]:
            card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            card.setFixedHeight(130)
            cards_row.addWidget(card)
        layout.addLayout(cards_row)

        # ── Quick actions ──
        layout.addWidget(self._make_actions_card())

        # ── Bottom row: pipeline + recent ──
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(16)
        self.pipeline_card = self._make_pipeline_card()
        self.recent_card   = self._make_recent_card()
        bottom_row.addWidget(self.pipeline_card, 4)
        bottom_row.addWidget(self.recent_card,   6)
        layout.addLayout(bottom_row)
        layout.addStretch()

    # ── 섹션 위젯 생성 ────────────────────────────────────────────────────────

    def _make_welcome_banner(self) -> QWidget:
        banner = QWidget()
        banner.setObjectName("section_card")
        banner.setStyleSheet(
            "#section_card {"
            "  background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            "    stop:0 #F0EBE0, stop:0.6 #EDE8DC, stop:1 #E8DFD0);"
            "  border: 1px solid #D4C9B5;"
            "  border-radius: 14px;"
            "}"
        )
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(0)

        text_col = QVBoxLayout()
        text_col.setSpacing(6)
        title = QLabel("DocuSearch AI")
        title.setStyleSheet(
            "color: #3D3530; font-size: 22px; font-weight: bold;"
            "background: transparent; letter-spacing: -0.5px;"
        )
        sub = QLabel("모든 문서는 로컬에서만 처리됩니다 — 인터넷 연결 없이 완전히 오프라인으로 동작합니다")
        sub.setStyleSheet("color: #9A8E84; font-size: 12px; background: transparent;")
        sub.setWordWrap(True)
        text_col.addWidget(title)
        text_col.addWidget(sub)
        layout.addLayout(text_col, stretch=1)

        privacy = QLabel("🔒  100% Local")
        privacy.setStyleSheet(
            "background: #E8F5EE; color: #2d8a50; border-radius: 20px;"
            "padding: 6px 14px; font-size: 11px; font-weight: bold; border: 1px solid #C0E4CE;"
        )
        layout.addWidget(privacy)
        return banner

    def _make_search_card(self) -> QWidget:
        """파일명 검색 바 카드."""
        card = QWidget()
        card.setObjectName("section_card")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(12)

        # 돋보기 아이콘
        icon_lbl = QLabel("🔍")
        icon_lbl.setStyleSheet("font-size: 16px; background: transparent;")
        layout.addWidget(icon_lbl)

        # 검색 입력
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("파일명으로 검색…  (예: 보고서, .pdf)")
        self._search_input.setObjectName("search_bar")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.textChanged.connect(self._on_search_changed)
        layout.addWidget(self._search_input, stretch=1)

        return card

    def _make_search_results_card(self) -> QWidget:
        """검색 결과 카드 (동적으로 채워짐)."""
        card = QWidget()
        card.setObjectName("section_card")
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(12)

        header = QHBoxLayout()
        self._search_result_title = QLabel("검색 결과")
        self._search_result_title.setObjectName("card_title")
        self._search_result_count = QLabel("")
        self._search_result_count.setStyleSheet(
            "background: #EDE8DC; color: #7A6E64; border-radius: 10px;"
            "padding: 2px 10px; font-size: 11px; font-weight: bold; border: 1px solid #D4C9B5;"
        )
        header.addWidget(self._search_result_title)
        header.addStretch()
        header.addWidget(self._search_result_count)
        v.addLayout(header)

        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        v.addWidget(div)

        self._search_results_layout = QVBoxLayout()
        self._search_results_layout.setSpacing(6)
        v.addLayout(self._search_results_layout)

        return card

    def _make_actions_card(self) -> QWidget:
        card = QWidget()
        card.setObjectName("section_card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("빠른 실행")
        title.setObjectName("card_title")
        hint = QLabel("자주 사용하는 기능에 빠르게 접근합니다")
        hint.setObjectName("card_hint")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(hint)
        layout.addLayout(header)

        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        layout.addWidget(div)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        upload_btn = QPushButton("↑   문서 업로드")
        upload_btn.setObjectName("action_btn_primary")
        upload_btn.setFixedHeight(42)
        upload_btn.setCursor(Qt.PointingHandCursor)
        upload_btn.clicked.connect(self.go_upload)

        search_btn = QPushButton("🔍   검색 & Q&A")
        search_btn.setObjectName("action_btn")
        search_btn.setFixedHeight(42)
        search_btn.setCursor(Qt.PointingHandCursor)
        search_btn.clicked.connect(self.go_search)

        summary_btn = QPushButton("📋   요약 생성")
        summary_btn.setObjectName("action_btn")
        summary_btn.setFixedHeight(42)
        summary_btn.setCursor(Qt.PointingHandCursor)
        summary_btn.clicked.connect(self.go_summary)

        new_file_btn = QPushButton("＋   새 파일")
        new_file_btn.setObjectName("action_btn")
        new_file_btn.setFixedHeight(42)
        new_file_btn.setCursor(Qt.PointingHandCursor)
        new_file_btn.clicked.connect(self.go_new_file)

        btn_row.addWidget(upload_btn)
        btn_row.addWidget(search_btn)
        btn_row.addWidget(summary_btn)
        btn_row.addWidget(new_file_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        return card

    def _make_pipeline_card(self) -> QWidget:
        card = QWidget()
        card.setObjectName("section_card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        title = QLabel("파이프라인 현황")
        title.setObjectName("card_title")
        layout.addWidget(title)

        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        layout.addWidget(div)

        self._pipe = {}
        rows_cfg = [
            ("Processing", "처리 중",     "#facc15"),
            ("Queued",     "대기 중",     "#9A8E84"),
            ("Completed",  "완료",        "#4ade80"),
            ("Failed",     "실패",        "#f87171"),
        ]
        for key, label, color in rows_cfg:
            row = _PipelineRow(label, color)
            layout.addWidget(row)
            self._pipe[key] = row

        layout.addStretch()
        return card

    def _make_recent_card(self) -> QWidget:
        card = QWidget()
        card.setObjectName("section_card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("최근 업로드")
        title.setObjectName("card_title")
        header.addWidget(title, stretch=1)
        layout.addLayout(header)

        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        layout.addWidget(div)

        self.recent_list_layout = QVBoxLayout()
        self.recent_list_layout.setSpacing(8)
        layout.addLayout(self.recent_list_layout)

        self._empty_hint = QLabel("업로드된 문서가 없습니다")
        self._empty_hint.setObjectName("empty_hint")
        self._empty_hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._empty_hint)
        layout.addStretch()
        return card

    # ── 파일명 검색 ───────────────────────────────────────────────────────────

    def _on_search_changed(self, text: str):
        """검색어 변경 시 실시간 결과 갱신."""
        query = text.strip()

        # 검색어 없으면 결과 카드 숨김
        if not query:
            self._search_results_card.setVisible(False)
            return

        # DB 검색
        try:
            results = search_documents_by_name(query)
        except Exception:
            results = [
                d for d in get_all_documents()
                if query.lower() in d.filename.lower()
            ]

        # 기존 결과 제거
        while self._search_results_layout.count():
            item = self._search_results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        count = len(results)
        self._search_result_count.setText(f"{count}개")

        if not results:
            empty = QLabel(f"'{query}'에 대한 검색 결과가 없습니다")
            empty.setObjectName("empty_hint")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("padding: 16px 0;")
            self._search_results_layout.addWidget(empty)
        else:
            for doc in results[:30]:   # 최대 30개
                date_str = doc.created_at.strftime("%m/%d %H:%M") if doc.created_at else ""
                self._search_results_layout.addWidget(
                    DocItemWidget(doc.filename, date_str, doc.status)
                )

        self._search_results_card.setVisible(True)

    # ── 데이터 갱신 ───────────────────────────────────────────────────────────

    def refresh(self, *args):
        docs = get_all_documents()

        total   = len(docs)
        indexed = sum(1 for d in docs if d.status == "READY")
        pending = sum(1 for d in docs if d.status in ("PROCESSING", "UPLOADED"))
        failed  = sum(1 for d in docs if d.status == "FAILED")

        self.card_total.set_value(total)
        self.card_indexed.set_value(indexed)
        self.card_pending.set_value(pending)
        self.card_failed.set_value(failed)

        self._pipe["Processing"].set_count(sum(1 for d in docs if d.status == "PROCESSING"))
        self._pipe["Queued"].set_count(sum(1 for d in docs if d.status == "UPLOADED"))
        self._pipe["Completed"].set_count(indexed)
        self._pipe["Failed"].set_count(failed)

        # clear recent list
        while self.recent_list_layout.count():
            item = self.recent_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        recent = docs[:5]
        self._empty_hint.setVisible(len(recent) == 0)

        for doc in recent:
            date_str = doc.created_at.strftime("%m/%d %H:%M") if doc.created_at else ""
            self.recent_list_layout.addWidget(
                DocItemWidget(doc.filename, date_str, doc.status)
            )

        # 검색 결과도 갱신 (입력 중이면)
        current_query = self._search_input.text().strip()
        if current_query:
            self._on_search_changed(current_query)
