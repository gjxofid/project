"""대시보드 (웜 스튜디오 · 시안 C).

왼쪽: AI 질문창 → 문서 현황 4칸 → 빠른 실행 · 최근 문서
오른쪽: 주요 연락처 패널
헤더의 파일 이름 검색은 set_search() 로 들어와 검색 결과 카드를 띄운다.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QFrame, QScrollArea, QSizePolicy, QLineEdit,
)
from PySide6.QtCore import Qt, Signal

from gui import icons
from gui.animated_progress import CountUpLabel
from gui.hover_fx import add_hover_lift
from gui.contact_widget import ContactPanel
from gui.followup_card import FollowUpCard
from services.document_service import get_all_documents, search_documents_by_name


_ACCENT = "#2F5D8A"
_MUTED = "#556170"

_FILE_TILE = {
    # 확장자 → (표시, 배경, 글자)
    "pdf":  ("PDF", "#F7E1DE", "#8E342B"),
    "docx": ("DOC", "#E2E8F2", "#2D4A7A"),
    "doc":  ("DOC", "#E2E8F2", "#2D4A7A"),
}

_STATUS_BADGE = {
    "READY":      ("완료",    "badge_indexed"),
    "PROCESSING": ("처리 중", "badge_processing"),
    "UPLOADED":   ("대기 중", "badge_processing"),
    "FAILED":     ("실패",    "badge_failed"),
}

_ASK_CHIPS = [
    ("최근 문서 요약",       "가장 최근에 올린 문서의 핵심 내용을 요약해줘"),
    ("핵심 개념만 뽑기",     "내 문서들에서 중요한 핵심 개념만 정리해줘"),
    ("발표 자료 초안 만들기", "내 문서를 바탕으로 발표 자료 목차와 슬라이드별 핵심 문장을 만들어줘"),
]


def _transparent(w: QWidget) -> QWidget:
    """버튼 안 라벨이 클릭을 가로채지 않도록."""
    w.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    return w


def _card(name: str = "section_card") -> QWidget:
    card = QWidget()
    card.setObjectName(name)
    card.setAttribute(Qt.WA_StyledBackground, True)
    return card


def _size_text(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.1f}MB"
    return f"{max(1, n // 1024)}KB"


class StatTile(QWidget):
    """문서 현황 한 칸. dark=True 이면 진한 갈색 강조 카드."""

    def __init__(self, label: str, dot: str = None, dark: bool = False):
        super().__init__()
        self.setObjectName("stat_card_dark" if dark else "stat_card")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(96)
        add_hover_lift(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(8)
        if dot:
            d = QLabel()
            d.setFixedSize(8, 8)
            d.setStyleSheet(f"background: {dot}; border-radius: 4px;")
            row.addWidget(d)
        lbl = QLabel(label)
        lbl.setObjectName("stat_label")
        row.addWidget(lbl)
        row.addStretch()
        layout.addLayout(row)

        self.number = CountUpLabel(suffix="", duration_ms=420)
        self.number.setObjectName("stat_number")
        self.number.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.number.set_value(0, animate=False)
        layout.addWidget(self.number)
        layout.addStretch()

    def set_value(self, n: int):
        self.number.set_value(n)


class QuickRow(QPushButton):
    """빠른 실행 한 줄 — 아이콘 타일 · 제목/설명 · 화살표."""

    def __init__(self, icon_name: str, title: str, sub: str):
        super().__init__()
        self.setObjectName("quick_row")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(64)
        add_hover_lift(self, pressable=True)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(14)

        tile = _transparent(_card("icon_tile"))
        tile.setFixedSize(36, 36)
        t = QHBoxLayout(tile)
        t.setContentsMargins(0, 0, 0, 0)
        ic = QLabel()
        ic.setPixmap(icons.pixmap(icon_name, _ACCENT, 18))
        ic.setAlignment(Qt.AlignCenter)
        t.addWidget(ic)
        row.addWidget(tile)

        col = QVBoxLayout()
        col.setSpacing(2)
        col.addStretch()
        t1 = _transparent(QLabel(title))
        t1.setStyleSheet("font-size: 14px; font-weight: bold;")
        t2 = _transparent(QLabel(sub))
        t2.setStyleSheet(f"font-size: 12px; color: {_MUTED};")
        col.addWidget(t1)
        col.addWidget(t2)
        col.addStretch()
        row.addLayout(col, stretch=1)

        arrow = _transparent(QLabel())
        arrow.setPixmap(icons.pixmap("chevron", _MUTED, 16))
        row.addWidget(arrow)


class DocItemWidget(QWidget):
    """최근 문서 / 검색 결과 한 줄."""

    def __init__(self, filename: str, meta: str, status: str):
        super().__init__()
        self.setObjectName("doc_item")
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 12, 4, 12)
        layout.setSpacing(12)

        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        text, bg, fg = _FILE_TILE.get(ext, ("TXT", "#E1E7EE", "#1B3A57"))
        tile = QLabel(text)
        tile.setFixedSize(40, 48)
        tile.setAlignment(Qt.AlignHCenter | Qt.AlignBottom)
        tile.setStyleSheet(
            f"background: {bg}; color: {fg}; font-size: 10px; font-weight: bold;"
            "border-radius: 6px; padding-bottom: 7px;"
        )
        layout.addWidget(tile)

        info = QVBoxLayout()
        info.setSpacing(2)
        display_name = filename[:40] + "…" if len(filename) > 40 else filename
        name_lbl = QLabel(display_name)
        name_lbl.setObjectName("doc_name")
        name_lbl.setToolTip(filename)
        meta_lbl = QLabel(meta)
        meta_lbl.setObjectName("doc_date")
        info.addWidget(name_lbl)
        info.addWidget(meta_lbl)
        layout.addLayout(info, stretch=1)

        badge_text, badge_style = _STATUS_BADGE.get(status, ("알 수 없음", "badge_failed"))
        badge = QLabel(badge_text)
        badge.setObjectName(badge_style)
        layout.addWidget(badge)


def _doc_item(doc) -> DocItemWidget:
    when = doc.created_at.strftime("%m/%d %H:%M") if doc.created_at else ""
    meta = " · ".join(x for x in (when, _size_text(doc.file_size)) if x)
    return DocItemWidget(doc.filename, meta, doc.status)


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w:
            w.hide()            # deleteLater 전까지 화면에 남아 겹치는 것 방지
            w.setParent(None)
            w.deleteLater()


class DashboardWidget(QWidget):
    go_upload    = Signal()
    go_search    = Signal()
    go_summary   = Signal()
    go_new_file  = Signal()
    ask_question = Signal(str)

    def __init__(self):
        super().__init__()
        self._query = ""
        self._setup_ui()

    def _setup_ui(self):
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll, stretch=1)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 16, 12, 32)
        layout.setSpacing(20)

        self._search_results_card = self._make_search_results_card()
        self._search_results_card.setVisible(False)
        layout.addWidget(self._search_results_card)

        layout.addWidget(self._make_ask_card())

        stats = QGridLayout()
        stats.setSpacing(16)
        self.card_total   = StatTile("전체 문서", dark=True)
        self.card_indexed = StatTile("검색 준비 완료", dot="#3B7D5E")
        self.card_pending = StatTile("처리 중",       dot="#B9771F")
        self.card_failed  = StatTile("실패",          dot="#B5473C")
        for i, tile in enumerate([self.card_total, self.card_indexed, self.card_pending, self.card_failed]):
            stats.addWidget(tile, 0, i)
        layout.addLayout(stats)

        bottom = QHBoxLayout()
        bottom.setSpacing(20)
        bottom.addWidget(self._make_actions_card(), 4)
        bottom.addWidget(self._make_recent_card(), 6)
        layout.addLayout(bottom)
        layout.addStretch()

        # ── 오른쪽: 주요 연락처 (PLAN_14) ──
        side = QWidget()
        side.setFixedWidth(340)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(12, 16, 32, 32)
        side_layout.setSpacing(12)
        self.followup_card = FollowUpCard()
        side_layout.addWidget(self.followup_card)
        self.contact_panel = ContactPanel()
        self.contact_panel.mail_sent.connect(self.followup_card.refresh)
        side_layout.addWidget(self.contact_panel)
        outer.addWidget(side)

    # ── 섹션 ────────────────────────────────────────────────────────────────

    def _make_ask_card(self) -> QWidget:
        card = _card()
        v = QVBoxLayout(card)
        v.setContentsMargins(26, 22, 26, 22)
        v.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(8)
        spark = QLabel()
        spark.setPixmap(icons.pixmap("sparkle", _ACCENT, 18))
        head.addWidget(spark)
        t = QLabel("AI에게 묻기")
        t.setStyleSheet(f"color: {_ACCENT}; font-size: 13px; font-weight: bold;")
        head.addWidget(t)
        head.addStretch()
        hint = QLabel("로컬 AI가 내 문서만 근거로 답해요")
        hint.setObjectName("card_hint")
        head.addWidget(hint)
        v.addLayout(head)

        box = _card("ask_box")
        box.setFixedHeight(60)
        row = QHBoxLayout(box)
        row.setContentsMargins(18, 6, 6, 6)
        row.setSpacing(10)
        self._ask_input = QLineEdit()
        self._ask_input.setPlaceholderText("예: 운영체제 중간고사 범위만 정리해줘")
        self._ask_input.returnPressed.connect(self._on_ask)
        row.addWidget(self._ask_input, stretch=1)
        ask_btn = QPushButton("질문하기")
        ask_btn.setObjectName("ask_btn")
        ask_btn.setFixedHeight(48)
        ask_btn.setCursor(Qt.PointingHandCursor)
        ask_btn.clicked.connect(self._on_ask)
        row.addWidget(ask_btn)
        v.addWidget(box)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        for label, prompt in _ASK_CHIPS:
            chip = QPushButton(label)
            chip.setObjectName("chip_btn")
            chip.setFixedHeight(34)
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _, p=prompt: self._fill_ask(p))
            chips.addWidget(chip)
        chips.addStretch()
        v.addLayout(chips)
        return card

    def _make_search_results_card(self) -> QWidget:
        card = _card()
        v = QVBoxLayout(card)
        v.setContentsMargins(24, 18, 24, 14)
        v.setSpacing(6)

        header = QHBoxLayout()
        self._search_result_title = QLabel("검색 결과")
        self._search_result_title.setObjectName("card_title")
        self._search_result_count = QLabel("")
        self._search_result_count.setObjectName("tag_badge")
        header.addWidget(self._search_result_title)
        header.addStretch()
        header.addWidget(self._search_result_count)
        v.addLayout(header)

        self._search_results_layout = QVBoxLayout()
        self._search_results_layout.setSpacing(0)
        v.addLayout(self._search_results_layout)
        return card

    def _make_actions_card(self) -> QWidget:
        card = _card()
        card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 20, 22, 20)
        v.setSpacing(10)

        title = QLabel("빠른 실행")
        title.setObjectName("card_title")
        v.addWidget(title)
        v.addSpacing(4)

        for icon_name, t, sub, sig in [
            ("upload",    "문서 업로드",    "PDF · DOCX 올리기",      self.go_upload),
            ("file_plus", "새 파일 만들기", "45가지 형식", self.go_new_file),
            ("sparkle",   "AI 요약",        "긴 문서를 한 장으로",             self.go_summary),
            ("search",    "검색 & Q&A",     "내용으로 찾기",              self.go_search),
        ]:
            btn = QuickRow(icon_name, t, sub)
            btn.clicked.connect(sig)
            v.addWidget(btn)
        v.addStretch()
        return card

    def _make_recent_card(self) -> QWidget:
        card = _card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 20, 22, 16)
        v.setSpacing(4)

        header = QHBoxLayout()
        title = QLabel("최근 문서")
        title.setObjectName("card_title")
        header.addWidget(title)
        header.addStretch()
        more = QPushButton("전체 보기")
        more.setCursor(Qt.PointingHandCursor)
        more.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {_ACCENT};"
            "font-size: 13px; font-weight: bold; padding: 4px 0; }"
            "QPushButton:hover { color: #1B3A57; }"
        )
        more.clicked.connect(self.go_search)
        header.addWidget(more)
        v.addLayout(header)

        self.recent_list_layout = QVBoxLayout()
        self.recent_list_layout.setSpacing(0)
        v.addLayout(self.recent_list_layout)

        self._empty_hint = QLabel("아직 올린 문서가 없어요\n빠른 실행 › 문서 업로드로 시작하세요")
        self._empty_hint.setObjectName("empty_hint")
        self._empty_hint.setAlignment(Qt.AlignCenter)
        self._empty_hint.setMinimumHeight(140)
        v.addWidget(self._empty_hint)
        v.addStretch()
        return card

    # ── 동작 ────────────────────────────────────────────────────────────────

    def _fill_ask(self, prompt: str):
        self._ask_input.setText(prompt)
        self._ask_input.setFocus()

    def _on_ask(self):
        question = self._ask_input.text().strip()
        if question:
            self.ask_question.emit(question)
            self._ask_input.clear()

    def set_search(self, text: str):
        """헤더 검색창 → 파일 이름 검색 결과 카드."""
        self._query = text.strip()
        if not self._query:
            self._search_results_card.setVisible(False)
            return

        try:
            results = search_documents_by_name(self._query)
        except Exception:
            results = [d for d in get_all_documents() if self._query.lower() in d.filename.lower()]

        _clear(self._search_results_layout)
        self._search_result_count.setText(f"{len(results)}개")
        if not results:
            empty = QLabel(f"'{self._query}'에 해당하는 파일이 없어요")
            empty.setObjectName("empty_hint")
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(60)
            self._search_results_layout.addWidget(empty)
        else:
            for doc in results[:30]:
                self._search_results_layout.addWidget(_doc_item(doc))
        self._search_results_card.setVisible(True)

    def refresh(self, *args):
        self.followup_card.refresh()
        docs = get_all_documents()

        self.card_total.set_value(len(docs))
        self.card_indexed.set_value(sum(1 for d in docs if d.status == "READY"))
        self.card_pending.set_value(sum(1 for d in docs if d.status in ("PROCESSING", "UPLOADED")))
        self.card_failed.set_value(sum(1 for d in docs if d.status == "FAILED"))

        _clear(self.recent_list_layout)
        recent = docs[:5]
        self._empty_hint.setVisible(not recent)
        for doc in recent:
            self.recent_list_layout.addWidget(_doc_item(doc))

        if self._query:
            self.set_search(self._query)
