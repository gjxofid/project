from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStackedWidget, QLabel, QPushButton, QFrame,
    QLineEdit, QSizePolicy, QSpacerItem
)
from PySide6.QtCore import Qt, QSize, QTimer, QEvent
from PySide6.QtGui import QFont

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
    ("대시보드",   "⊞",  "dashboard"),
    ("업로드",     "↑",  "upload"),
    ("새 파일",    "＋", "new_file"),
    ("문서",       "≡",  "documents"),
    ("검색 & Q&A", "🔍", "search"),
    ("요약",       "📋", "summary"),
    ("카테고리",   "🏷",  "categories"),
    ("드라이브",   "💾", "drives"),
]

NAV_BOTTOM = [
    ("설정",   "⚙",  "settings"),
    ("도움말", "?",  None),
]


class NavButton(QPushButton):
    def __init__(self, icon: str, label: str):
        super().__init__(f"  {icon}   {label}")
        self.setObjectName("nav_btn")
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def set_active(self, active: bool):
        self.setObjectName("nav_btn_active" if active else "nav_btn")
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
        sidebar.setFixedWidth(226)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 22, 14, 18)
        sb_layout.setSpacing(2)

        # 로고
        logo_row = QHBoxLayout()
        logo_row.setSpacing(12)

        logo_box = QWidget()
        logo_box.setObjectName("logo_box")
        logo_box.setFixedSize(36, 36)
        logo_inner = QHBoxLayout(logo_box)
        logo_inner.setContentsMargins(0, 0, 0, 0)
        logo_lbl = QLabel("S")
        logo_lbl.setObjectName("logo_letter")
        logo_lbl.setAlignment(Qt.AlignCenter)
        logo_inner.addWidget(logo_lbl)
        logo_row.addWidget(logo_box)

        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        app_name = QLabel("SecondMind")
        app_name.setObjectName("app_name")
        app_sub = QLabel("Local RAG System")
        app_sub.setObjectName("app_sub")
        name_col.addWidget(app_name)
        name_col.addWidget(app_sub)
        logo_row.addLayout(name_col)
        logo_row.addStretch()
        sb_layout.addLayout(logo_row)
        sb_layout.addSpacing(22)

        # MAIN section
        main_label = QLabel("MAIN")
        main_label.setObjectName("section_label")
        sb_layout.addWidget(main_label)
        sb_layout.addSpacing(6)

        for label, icon, key in NAV_ITEMS:
            btn = NavButton(icon, label)
            btn.clicked.connect(lambda _, k=key: self._navigate(k))
            self._nav_buttons[key] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch()

        # divider
        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        div.setStyleSheet("background-color: #E0D8C8; max-height: 1px;")
        sb_layout.addWidget(div)
        sb_layout.addSpacing(10)

        # SUPPORT section
        support_label = QLabel("SUPPORT")
        support_label.setObjectName("section_label")
        sb_layout.addWidget(support_label)
        sb_layout.addSpacing(6)

        for label, icon, key in NAV_BOTTOM:
            btn = NavButton(icon, label)
            if key:
                btn.clicked.connect(lambda _, k=key: self._navigate(k))
                self._nav_buttons[key] = btn
            sb_layout.addWidget(btn)

        # local badge at bottom
        sb_layout.addSpacing(14)
        local_badge = QLabel("🔒  Offline · Private")
        local_badge.setAlignment(Qt.AlignCenter)
        local_badge.setStyleSheet(
            "color: #9A8E84; font-size: 10px; background: transparent;"
            "letter-spacing: 0.5px;"
        )
        sb_layout.addWidget(local_badge)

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
        bar.setFixedHeight(62)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(28, 0, 24, 0)
        layout.setSpacing(16)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.header_title = QLabel("대시보드")
        self.header_title.setObjectName("page_title")
        self.header_subtitle = QLabel("문서 검색 플랫폼 현황을 한눈에 확인합니다")
        self.header_subtitle.setObjectName("page_subtitle")
        title_col.addWidget(self.header_title)
        title_col.addWidget(self.header_subtitle)
        layout.addLayout(title_col, stretch=1)

        search = QLineEdit()
        search.setObjectName("search_bar")
        search.setPlaceholderText("문서 검색...")
        search.setFixedHeight(36)
        layout.addWidget(search)

        self.status_lbl = QLabel("준비")
        self.status_lbl.setStyleSheet(
            "color: #9A8E84; font-size: 11px; background: transparent; min-width: 60px;"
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
            "color: #7A6E64; font-size: 13px; font-weight: bold; background: transparent;"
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
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(self.search_widget, "  검색  ")
        tabs.addTab(self.qa_widget,     "  Q&A  ")
        layout.addWidget(tabs, stretch=1)

        return page

    PAGE_META = {
        "dashboard":  (0, "대시보드",   "문서 검색 플랫폼 현황을 한눈에 확인합니다"),
        "upload":     (1, "업로드",     "PDF · DOCX 파일을 업로드하고 처리 상태를 확인합니다"),
        "documents":  (2, "문서",       "등록된 모든 문서 목록"),
        "search":     (3, "검색 & Q&A", "문서를 검색하거나 AI에게 질문하세요"),
        "summary":    (4, "요약",       "문서 전체를 AI가 자동으로 요약합니다"),
        "categories": (5, "카테고리",   "카테고리를 관리하고 문서를 분류합니다"),
        "drives":     (6, "드라이브",   "USB · 외장 드라이브 — 가져오기 / 내보내기"),
        "settings":   (7, "설정",       "모델 및 검색 파라미터를 설정합니다"),
        "new_file":   (8, "새 파일",    "PDF · Word · PowerPoint · Excel 등 새 파일을 만듭니다"),
    }

    def _navigate(self, key: str):
        for k, btn in self._nav_buttons.items():
            btn.set_active(k == key)

        idx, title, subtitle = self.PAGE_META[key]
        self.stack.setCurrentIndex(idx)
        self.header_title.setText(title)
        self.header_subtitle.setText(subtitle)

        if key == "dashboard":
            self.dashboard.refresh()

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
