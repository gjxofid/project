from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStackedWidget, QLabel, QPushButton,
    QLineEdit, QSizePolicy
)
from datetime import datetime

from PySide6.QtCore import Qt

from gui import icons
from gui.upload_widget import UploadWidget
from gui.document_list_widget import DocumentListWidget
from gui.search_widget import SearchWidget
from gui.qa_widget import QAWidget
from gui.summary_widget import SummaryWidget
from gui.dashboard_widget import DashboardWidget
from gui.category_widget import CategoryWidget
from gui.settings_widget import SettingsWidget
from gui.drive_widget import DriveWidget
from gui.file_creator_widget import FileCreatorWidget


NAV_ITEMS = [
    ("대시보드",   "dashboard", "dashboard"),
    ("업로드",     "upload",    "upload"),
    ("새 파일",    "file_plus", "new_file"),
    ("문서",       "files",     "documents"),
    ("검색 && Q&&A", "search",  "search"),
    ("AI 요약",    "sparkle",   "summary"),
    ("카테고리",   "tag",       "categories"),
    ("드라이브",   "drive",     "drives"),
]

NAV_BOTTOM = [
    ("설정",   "settings", "settings"),
    ("도움말", "help",     None),
]

_NAV_COLOR = "#E3D7C6"
_NAV_COLOR_ACTIVE = "#FFF6EA"
_WEEKDAYS = "월화수목금토일"


class NavButton(QPushButton):
    def __init__(self, icon_name: str, label: str):
        super().__init__(f"  {label}")
        self._icon_name = icon_name
        self.setObjectName("nav_btn")
        self.setIcon(icons.icon(icon_name, _NAV_COLOR))
        self.setIconSize(icons.icon_size(18))
        self.setFixedHeight(42)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def set_active(self, active: bool):
        self.setObjectName("nav_btn_active" if active else "nav_btn")
        self.setIcon(icons.icon(self._icon_name, _NAV_COLOR_ACTIVE if active else _NAV_COLOR))
        self.style().unpolish(self)
        self.style().polish(self)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SecondMind")
        self.setMinimumSize(1280, 780)
        self._nav_buttons: dict[str, NavButton] = {}
        self._setup_ui()
        self._navigate("dashboard")

    def _setup_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── 사이드바 ──
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WA_StyledBackground, True)
        sidebar.setFixedWidth(248)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 26, 16, 20)
        sb_layout.setSpacing(4)

        # 로고
        logo_row = QHBoxLayout()
        logo_row.setContentsMargins(8, 0, 0, 0)
        logo_row.setSpacing(12)

        logo_box = QWidget()
        logo_box.setObjectName("logo_box")
        logo_box.setAttribute(Qt.WA_StyledBackground, True)
        logo_box.setFixedSize(38, 38)
        logo_inner = QHBoxLayout(logo_box)
        logo_inner.setContentsMargins(0, 0, 0, 0)
        logo_lbl = QLabel("S")
        logo_lbl.setObjectName("logo_letter")
        logo_lbl.setAlignment(Qt.AlignCenter)
        logo_inner.addWidget(logo_lbl)
        logo_row.addWidget(logo_box)

        name_col = QVBoxLayout()
        name_col.setSpacing(2)
        app_name = QLabel("SecondMind")
        app_name.setObjectName("app_name")
        app_sub = QLabel("로컬 AI 문서 비서")
        app_sub.setObjectName("app_sub")
        name_col.addWidget(app_name)
        name_col.addWidget(app_sub)
        logo_row.addLayout(name_col)
        logo_row.addStretch()
        sb_layout.addLayout(logo_row)
        sb_layout.addSpacing(26)

        main_label = QLabel("메뉴")
        main_label.setObjectName("section_label")
        sb_layout.addWidget(main_label)
        sb_layout.addSpacing(4)

        for label, icon_name, key in NAV_ITEMS:
            btn = NavButton(icon_name, label)
            btn.clicked.connect(lambda _, k=key: self._navigate(k))
            self._nav_buttons[key] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch()

        for label, icon_name, key in NAV_BOTTOM:
            btn = NavButton(icon_name, label)
            if key:
                btn.clicked.connect(lambda _, k=key: self._navigate(k))
                self._nav_buttons[key] = btn
            sb_layout.addWidget(btn)

        # 오프라인 배지
        sb_layout.addSpacing(12)
        badge = QWidget()
        badge.setObjectName("privacy_badge")
        badge.setAttribute(Qt.WA_StyledBackground, True)
        badge_row = QHBoxLayout(badge)
        badge_row.setContentsMargins(12, 10, 12, 10)
        badge_row.setSpacing(10)
        lock = QLabel()
        lock.setPixmap(icons.pixmap("lock", "#D7E8C8", 16))
        badge_row.addWidget(lock)
        badge_row.addWidget(QLabel("100% 오프라인 · 내 컴퓨터에서만"), stretch=1)
        sb_layout.addWidget(badge)

        root_layout.addWidget(sidebar)

        # ── 메인 영역 ──
        main_area = QWidget()
        main_layout = QVBoxLayout(main_area)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.header_bar = self._make_header()
        main_layout.addWidget(self.header_bar)

        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack, stretch=1)

        # pages
        self.dashboard      = DashboardWidget()
        self.upload_page    = self._make_upload_page()
        self.documents_page = self._make_documents_page()
        self.search_page    = self._make_search_page()
        self.summary_page   = SummaryWidget()
        self.category_page  = CategoryWidget()
        self.drive_page     = DriveWidget()
        self.settings_page  = SettingsWidget()
        self.new_file_page  = FileCreatorWidget()

        self.stack.addWidget(self.dashboard)       # 0
        self.stack.addWidget(self.upload_page)     # 1
        self.stack.addWidget(self.documents_page)  # 2
        self.stack.addWidget(self.search_page)     # 3
        self.stack.addWidget(self.summary_page)    # 4
        self.stack.addWidget(self.category_page)   # 5
        self.stack.addWidget(self.drive_page)      # 6
        self.stack.addWidget(self.settings_page)   # 7
        self.stack.addWidget(self.new_file_page)   # 8

        root_layout.addWidget(main_area, stretch=1)

        # signals
        self.upload_widget.document_uploaded.connect(self._on_doc_event)
        self.upload_widget.processing_finished.connect(self._on_doc_event)
        self.upload_widget.processing_finished.connect(self.summary_page.refresh_docs)
        self.upload_widget.status_updated.connect(self.set_status)

        self.dashboard.go_upload.connect(lambda: self._navigate("upload"))
        self.dashboard.go_search.connect(lambda: self._navigate("search"))
        self.dashboard.go_summary.connect(lambda: self._navigate("summary"))
        self.dashboard.go_new_file.connect(lambda: self._navigate("new_file"))
        self.dashboard.ask_question.connect(self._ask_ai)
        self.dashboard.contact_panel.status_updated.connect(self.set_status)
        self.new_file_page.status_updated.connect(self.set_status)

        self.doc_list_upload.document_deleted.connect(self._on_doc_event)
        self.doc_list_main.document_deleted.connect(self._on_doc_event)

        self.upload_widget.processing_finished.connect(self._on_doc_event)
        self.doc_list_upload.document_deleted.connect(self._refresh_selectors)
        self.doc_list_main.document_deleted.connect(self._refresh_selectors)

        self.category_page.categories_changed.connect(self.doc_list_main.refresh)
        self.category_page.categories_changed.connect(self.doc_list_upload.refresh)

        self.drive_page.files_imported.connect(self._on_doc_event)
        self.drive_page.files_imported.connect(self.summary_page.refresh_docs)
        self.drive_page.status_updated.connect(self.set_status)

    def _make_header(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("header_bar")
        bar.setFixedHeight(96)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(32, 20, 32, 8)
        layout.setSpacing(14)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.header_subtitle = QLabel("")
        self.header_subtitle.setObjectName("page_subtitle")
        self.header_title = QLabel("대시보드")
        self.header_title.setObjectName("page_title")
        title_col.addWidget(self.header_subtitle)
        title_col.addWidget(self.header_title)
        layout.addLayout(title_col, stretch=1)

        # 파일 이름 검색 (대시보드 검색 결과로 연결)
        pill = QWidget()
        pill.setObjectName("search_pill")
        pill.setAttribute(Qt.WA_StyledBackground, True)
        pill.setFixedSize(320, 44)
        pill_row = QHBoxLayout(pill)
        pill_row.setContentsMargins(16, 0, 16, 0)
        pill_row.setSpacing(10)
        glass = QLabel()
        glass.setPixmap(icons.pixmap("search", "#6B5E55", 18))
        pill_row.addWidget(glass)
        self.header_search = QLineEdit()
        self.header_search.setPlaceholderText("파일 이름으로 검색")
        self.header_search.setClearButtonEnabled(True)
        self.header_search.textChanged.connect(self._on_header_search)
        pill_row.addWidget(self.header_search, stretch=1)
        layout.addWidget(pill)

        new_btn = QPushButton("  새 파일")
        new_btn.setObjectName("pill_primary")
        new_btn.setIcon(icons.icon("plus", "#FFFFFF"))
        new_btn.setFixedHeight(44)
        new_btn.setCursor(Qt.PointingHandCursor)
        new_btn.clicked.connect(lambda: self._navigate("new_file"))
        layout.addWidget(new_btn)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            "color: #6B5E55; font-size: 12px; background: transparent; min-width: 60px;"
        )
        layout.addWidget(self.status_lbl)

        return bar

    def _make_upload_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        self.upload_widget = UploadWidget()
        self.upload_widget.setMaximumWidth(520)
        layout.addWidget(self.upload_widget)

        sep = QLabel("처리 목록")
        sep.setStyleSheet(
            "color: #6B5E55; font-size: 13px; font-weight: bold; background: transparent;"
        )
        layout.addWidget(sep)

        self.doc_list_upload = DocumentListWidget()
        layout.addWidget(self.doc_list_upload, stretch=1)
        return page

    def _make_documents_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        self.doc_list_main = DocumentListWidget()
        layout.addWidget(self.doc_list_main, stretch=1)
        return page

    def _make_search_page(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.search_widget = SearchWidget()
        self.qa_widget = QAWidget()

        from PySide6.QtWidgets import QTabWidget
        self.search_tabs = QTabWidget()
        self.search_tabs.setDocumentMode(True)
        self.search_tabs.addTab(self.search_widget, "  검색  ")
        self.search_tabs.addTab(self.qa_widget,     "  Q&&A  ")
        layout.addWidget(self.search_tabs, stretch=1)

        return page

    PAGE_META = {
        "dashboard":  (0, "오늘은 어떤 문서를 살펴볼까요?", ""),
        "upload":     (1, "업로드",     "PDF · DOCX 파일을 업로드하고 처리 상태를 확인합니다"),
        "documents":  (2, "문서",       "등록된 모든 문서 목록"),
        "search":     (3, "검색 & Q&A", "문서를 검색하거나 AI에게 질문하세요"),
        "summary":    (4, "AI 요약",    "문서 전체를 AI가 자동으로 요약합니다"),
        "categories": (5, "카테고리",   "카테고리를 관리하고 문서를 분류합니다"),
        "drives":     (6, "드라이브",   "USB · 외장 드라이브 — 가져오기 / 내보내기"),
        "settings":   (7, "설정",       "모델 및 검색 파라미터를 설정합니다"),
        "new_file":   (8, "새 파일",    "PDF · Word · PowerPoint · Excel 등 새 파일을 만듭니다"),
    }

    def _navigate(self, key: str):
        for k, btn in self._nav_buttons.items():
            btn.set_active(k == key)

        idx, title, subtitle = self.PAGE_META[key]
        if key == "dashboard":
            now = datetime.now()
            subtitle = f"{now.month}월 {now.day}일 {_WEEKDAYS[now.weekday()]}요일"
        self.stack.setCurrentIndex(idx)
        self.header_title.setText(title)
        self.header_subtitle.setText(subtitle)

        if key == "dashboard":
            self.dashboard.refresh()

    def _on_header_search(self, text: str):
        if text.strip() and self.stack.currentIndex() != 0:
            self._navigate("dashboard")
        self.dashboard.set_search(text)

    def _ask_ai(self, question: str):
        self._navigate("search")
        self.search_tabs.setCurrentWidget(self.qa_widget)
        self.qa_widget.ask(question)

    def _on_doc_event(self, *args):
        self.dashboard.refresh()
        self.doc_list_upload.refresh()
        self.doc_list_main.refresh()
        self._refresh_selectors()

    def _refresh_selectors(self, *args):
        self.search_widget.refresh_files()
        self.qa_widget.refresh_files()

    def set_status(self, message: str):
        self.status_lbl.setText(message)
