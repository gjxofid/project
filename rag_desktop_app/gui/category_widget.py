"""
카테고리 관리 페이지
- 좌측: 카테고리 목록 (클릭 시 선택)
- 우측: 선택된 카테고리에 속한 파일 목록
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QDialog, QLineEdit, QDialogButtonBox, QMessageBox, QColorDialog,
    QFrame, QScrollArea, QSplitter,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

# ── 아이보리 팔레트 ──────────────────────────────────────────────────────────
_BG       = "#FDFBF7"
_BG_PANEL = "#F5F0E8"
_BG_CARD  = "#EDE8DC"
_BG_HOVER = "#E8DFD0"
_ACCENT   = "#8B7355"
_TEXT1    = "#3D3530"
_TEXT2    = "#7A6E64"
_TEXT3    = "#9A8E84"
_BORDER   = "#D4C9B5"
_BORDER_S = "#E0D8C8"


# ── 카테고리 추가/편집 다이얼로그 ─────────────────────────────────────────────

class CategoryDialog(QDialog):
    """카테고리 추가/편집 다이얼로그"""

    def __init__(self, parent=None, name: str = "", color: str = _ACCENT):
        super().__init__(parent)
        self.setWindowTitle("카테고리")
        self.setFixedSize(340, 210)
        self._color = color
        self._setup_ui(name)

    def _setup_ui(self, name: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(14)

        # 이름
        name_row = QHBoxLayout()
        name_lbl = QLabel("이름")
        name_lbl.setFixedWidth(42)
        name_lbl.setStyleSheet(f"color: {_TEXT2}; background: transparent;")
        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("카테고리 이름 입력")
        name_row.addWidget(name_lbl)
        name_row.addWidget(self.name_edit)
        layout.addLayout(name_row)

        # 색상
        color_row = QHBoxLayout()
        color_lbl = QLabel("색상")
        color_lbl.setFixedWidth(42)
        color_lbl.setStyleSheet(f"color: {_TEXT2}; background: transparent;")

        self.color_chip = QWidget()
        self.color_chip.setFixedSize(26, 26)
        self.color_chip.setStyleSheet(
            f"background-color: {self._color}; border-radius: 6px;"
        )

        self.color_hex_lbl = QLabel(self._color)
        self.color_hex_lbl.setStyleSheet(
            f"color: {_TEXT3}; font-size: 12px; background: transparent;"
        )

        self.color_btn = QPushButton("색상 선택")
        self.color_btn.setFixedHeight(30)
        self.color_btn.setCursor(Qt.PointingHandCursor)
        self.color_btn.clicked.connect(self._pick_color)

        color_row.addWidget(color_lbl)
        color_row.addWidget(self.color_chip)
        color_row.addWidget(self.color_hex_lbl)
        color_row.addStretch()
        color_row.addWidget(self.color_btn)
        layout.addLayout(color_row)

        layout.addStretch()

        # 확인/취소
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("확인")
        buttons.button(QDialogButtonBox.Cancel).setText("취소")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self):
        chosen = QColorDialog.getColor(QColor(self._color), self, "색상 선택")
        if chosen.isValid():
            self._color = chosen.name()
            self.color_chip.setStyleSheet(
                f"background-color: {self._color}; border-radius: 6px;"
            )
            self.color_hex_lbl.setText(self._color)

    def result_data(self):
        return self.name_edit.text().strip(), self._color


# ── 카테고리 행 ───────────────────────────────────────────────────────────────

class CategoryRow(QWidget):
    """카테고리 한 행: [색상 칩] [이름] [문서 수] [편집] [삭제]"""

    edit_requested   = Signal(int, str, str)   # cat_id, name, color
    delete_requested = Signal(int, str)         # cat_id, name
    clicked          = Signal(int, str, str)   # cat_id, name, color

    def __init__(self, cat_id: int, name: str, color: str,
                 doc_count: int, parent=None):
        super().__init__(parent)
        self._cat_id    = cat_id
        self._name      = name
        self._color     = color
        self._selected  = False
        self.setFixedHeight(52)
        self.setCursor(Qt.PointingHandCursor)
        self._apply_style()
        self._build(name, color, doc_count)

    # ── 스타일 ────────────────────────────────────────────────────────────────

    def _apply_style(self):
        if self._selected:
            self.setStyleSheet(
                f"QWidget#cat_row {{ background-color: {_BG_HOVER}; border-radius: 10px;"
                f"  border-left: 3px solid {_ACCENT}; }}"
                "QWidget { background: transparent; }"
            )
        else:
            self.setStyleSheet(
                f"QWidget#cat_row {{ background-color: {_BG_CARD}; border-radius: 10px; }}"
                f"QWidget#cat_row:hover {{ background-color: {_BG_HOVER}; }}"
                "QWidget { background: transparent; }"
            )

    def set_selected(self, val: bool):
        self._selected = val
        self._apply_style()

    # ── UI 구성 ───────────────────────────────────────────────────────────────

    def _build(self, name: str, color: str, doc_count: int):
        self.setObjectName("cat_row")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 10, 0)
        layout.setSpacing(12)

        # 색상 칩
        chip = QWidget()
        chip.setFixedSize(20, 20)
        chip.setStyleSheet(
            f"background-color: {color}; border-radius: 10px;"
            "min-width: 20px; min-height: 20px;"
        )
        chip.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(chip)

        # 이름
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet(
            f"color: {_TEXT1}; font-size: 13px; font-weight: bold;"
        )
        name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(name_lbl, stretch=1)

        # 문서 수
        count_lbl = QLabel(f"문서 {doc_count}개")
        count_lbl.setStyleSheet(f"color: {_TEXT3}; font-size: 11px;")
        count_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(count_lbl)

        # 편집 버튼
        edit_btn = QPushButton("편집")
        edit_btn.setFixedHeight(26)
        edit_btn.setStyleSheet(
            f"background-color: {_BG}; color: {_TEXT2}; border: 1px solid {_BORDER};"
            "border-radius: 6px; padding: 2px 12px; font-size: 12px;"
        )
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.clicked.connect(
            lambda: self.edit_requested.emit(self._cat_id, self._name, self._color)
        )
        layout.addWidget(edit_btn)

        # 삭제 버튼
        del_btn = QPushButton("삭제")
        del_btn.setFixedHeight(26)
        del_btn.setStyleSheet(
            "background-color: #FDE8E8; color: #c0392b; border: 1px solid #f5c5c5;"
            "border-radius: 6px; padding: 2px 12px; font-size: 12px;"
        )
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.clicked.connect(
            lambda: self.delete_requested.emit(self._cat_id, self._name)
        )
        layout.addWidget(del_btn)

    # ── 클릭 이벤트 ──────────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._cat_id, self._name, self._color)
        super().mousePressEvent(event)


# ── 카테고리 파일 패널 ────────────────────────────────────────────────────────

class _FileRow(QWidget):
    """파일 한 행"""

    def __init__(self, doc, parent=None):
        super().__init__(parent)
        self.setFixedHeight(58)
        self.setStyleSheet(
            f"QWidget#file_row {{ background-color: {_BG_CARD}; border: 1px solid {_BORDER};"
            "  border-radius: 10px; }"
            f"QWidget#file_row:hover {{ background-color: {_BG_HOVER}; }}"
            "QWidget { background: transparent; }"
        )
        self.setObjectName("file_row")
        self._build(doc)

    def _build(self, doc):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        # 파일 타입 아이콘
        ext = doc.filename.rsplit(".", 1)[-1].lower() if "." in doc.filename else ""
        icon_text = "PDF" if ext == "pdf" else "DOC" if ext in ("doc", "docx") else "TXT"
        icon = QLabel(icon_text)
        icon.setFixedSize(32, 32)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(
            "background: #EAF0F8; color: #60a5fa; font-size: 9px; font-weight: bold;"
            "border-radius: 7px; border: 1px solid #D0DFF0;"
        )
        layout.addWidget(icon)

        # 파일 정보
        info_col = QVBoxLayout()
        info_col.setSpacing(2)

        display_name = doc.filename[:38] + "…" if len(doc.filename) > 38 else doc.filename
        name_lbl = QLabel(display_name)
        name_lbl.setStyleSheet(
            f"color: {_TEXT1}; font-size: 12px; font-weight: bold;"
        )

        date_str = doc.created_at.strftime("%Y.%m.%d") if doc.created_at else ""
        size_str = (
            f"{doc.file_size // 1024:,}KB" if doc.file_size and doc.file_size >= 1024
            else f"{doc.file_size}B" if doc.file_size else ""
        )
        meta_lbl = QLabel(f"{date_str}  {size_str}".strip())
        meta_lbl.setStyleSheet(f"color: {_TEXT3}; font-size: 10px;")

        info_col.addWidget(name_lbl)
        info_col.addWidget(meta_lbl)
        layout.addLayout(info_col, stretch=1)

        # 상태 배지
        badge_cfg = {
            "READY":      ("완료",    "#E8F5EE", "#2d8a50"),
            "PROCESSING": ("처리 중", "#FFF8E0", "#b8860b"),
            "FAILED":     ("실패",    "#FDE8E8", "#c0392b"),
            "UPLOADED":   ("대기 중", "#FFF8E0", "#b8860b"),
        }
        text, bg, fg = badge_cfg.get(doc.status, ("알 수 없음", _BG_CARD, _TEXT3))
        badge = QLabel(text)
        badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 20px;"
            "padding: 3px 10px; font-size: 10px; font-weight: bold;"
        )
        layout.addWidget(badge)


class CategoryFilePanel(QWidget):
    """선택된 카테고리의 파일 목록을 표시하는 우측 패널"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 0, 0, 0)
        layout.setSpacing(12)

        # 헤더 (카테고리명 + 파일 수)
        header_row = QHBoxLayout()

        self._color_chip = QWidget()
        self._color_chip.setFixedSize(14, 14)
        self._color_chip.setStyleSheet(f"background-color: {_BG_CARD}; border-radius: 7px;")
        header_row.addWidget(self._color_chip)

        self._title_lbl = QLabel("카테고리를 선택하세요")
        self._title_lbl.setStyleSheet(
            f"color: {_TEXT1}; font-size: 14px; font-weight: bold; background: transparent;"
        )
        header_row.addWidget(self._title_lbl, stretch=1)

        self._count_lbl = QLabel("")
        self._count_lbl.setStyleSheet(
            f"background-color: {_BG_CARD}; color: {_TEXT2}; border-radius: 10px;"
            f"padding: 2px 10px; font-size: 11px; font-weight: bold;"
            f"border: 1px solid {_BORDER};"
        )
        header_row.addWidget(self._count_lbl)
        layout.addLayout(header_row)

        # 구분선
        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setStyleSheet(f"background: {_BORDER_S}; max-height: 1px;")
        layout.addWidget(div)

        # 파일 목록 (스크롤)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self._files_container = QWidget()
        self._files_container.setStyleSheet("background: transparent;")
        self._files_layout = QVBoxLayout(self._files_container)
        self._files_layout.setContentsMargins(0, 0, 4, 0)
        self._files_layout.setSpacing(6)
        self._files_layout.addStretch()

        scroll.setWidget(self._files_container)
        layout.addWidget(scroll, stretch=1)

        # 초기 빈 상태 레이블
        self._empty_lbl = QLabel("카테고리를 선택하면\n파일 목록이 표시됩니다")
        self._empty_lbl.setAlignment(Qt.AlignCenter)
        self._empty_lbl.setStyleSheet(
            f"color: {_TEXT3}; font-size: 13px; background: transparent; padding: 60px 0;"
        )
        self._files_layout.insertWidget(0, self._empty_lbl)

    # ── 공개 메서드 ──────────────────────────────────────────────────────────

    def load_category(self, cat_id: int, name: str, color: str):
        """카테고리 선택 시 해당 파일 목록을 로드."""
        from services.category_service import get_documents_by_category

        self._title_lbl.setText(name)
        self._color_chip.setStyleSheet(
            f"background-color: {color}; border-radius: 7px;"
        )

        # 기존 항목 제거 (맨 마지막 stretch는 유지)
        while self._files_layout.count() > 1:
            item = self._files_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        try:
            docs = get_documents_by_category(cat_id)
        except Exception as e:
            self._count_lbl.setText("오류")
            err_lbl = QLabel(f"파일 목록 로드 실패: {e}")
            err_lbl.setStyleSheet(f"color: #c0392b; background: transparent; padding: 20px 0;")
            err_lbl.setAlignment(Qt.AlignCenter)
            self._files_layout.insertWidget(0, err_lbl)
            return

        self._count_lbl.setText(f"총 {len(docs)}개")

        if not docs:
            empty = QLabel("이 카테고리에 파일이 없습니다")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(
                f"color: {_TEXT3}; font-size: 13px; background: transparent; padding: 60px 0;"
            )
            self._files_layout.insertWidget(0, empty)
            return

        for i, doc in enumerate(docs):
            self._files_layout.insertWidget(i, _FileRow(doc))

    def clear(self):
        """패널 초기화 (카테고리 선택 해제 시)."""
        while self._files_layout.count() > 1:
            item = self._files_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._title_lbl.setText("카테고리를 선택하세요")
        self._color_chip.setStyleSheet(f"background-color: {_BG_CARD}; border-radius: 7px;")
        self._count_lbl.setText("")
        self._empty_lbl = QLabel("카테고리를 선택하면\n파일 목록이 표시됩니다")
        self._empty_lbl.setAlignment(Qt.AlignCenter)
        self._empty_lbl.setStyleSheet(
            f"color: {_TEXT3}; font-size: 13px; background: transparent; padding: 60px 0;"
        )
        self._files_layout.insertWidget(0, self._empty_lbl)


# ── 카테고리 위젯 (메인 페이지) ───────────────────────────────────────────────

class CategoryWidget(QWidget):
    """카테고리 관리 페이지 (좌: 목록, 우: 파일 패널)"""

    categories_changed = Signal()

    def __init__(self):
        super().__init__()
        self._selected_id: int | None = None
        self._rows: dict[int, CategoryRow] = {}   # cat_id → row widget
        self._setup_ui()
        self.refresh()

    # ── UI 구성 ──────────────────────────────────────────────────────────────

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        # 헤더
        header = QHBoxLayout()
        title = QLabel("카테고리 관리")
        title.setStyleSheet(
            f"font-size: 15px; font-weight: bold; color: {_TEXT1}; background: transparent;"
        )
        header.addWidget(title)
        header.addStretch()
        add_btn = QPushButton("+ 카테고리 추가")
        add_btn.setFixedHeight(34)
        add_btn.setStyleSheet(
            f"background-color: {_ACCENT}; color: #ffffff; border-radius: 8px;"
            "padding: 6px 18px; font-size: 13px; font-weight: bold; border: none;"
        )
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._add_category)
        header.addWidget(add_btn)
        layout.addLayout(header)

        # 구분선
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"background-color: {_BORDER_S}; max-height: 1px;")
        layout.addWidget(line)

        # 투패널 레이아웃 (QSplitter)
        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet(
            "QSplitter::handle { background-color: #E0D8C8; width: 1px; }"
        )
        splitter.setHandleWidth(1)

        # ── 좌측: 카테고리 목록 ──
        left_panel = QWidget()
        left_panel.setMinimumWidth(240)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self._list_container = QWidget()
        self._list_container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 8, 0)
        self._list_layout.setSpacing(6)
        self._list_layout.addStretch()

        scroll.setWidget(self._list_container)
        left_layout.addWidget(scroll)

        # ── 우측: 파일 패널 ──
        self._file_panel = CategoryFilePanel()

        splitter.addWidget(left_panel)
        splitter.addWidget(self._file_panel)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 6)

        layout.addWidget(splitter, stretch=1)

    # ── 새로고침 ─────────────────────────────────────────────────────────────

    def refresh(self):
        # 기존 행 제거 (stretch 제외)
        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rows.clear()

        try:
            from services.category_service import get_all_categories
            cats = get_all_categories()
        except Exception as e:
            self._show_error(str(e))
            return

        if not cats:
            empty = QLabel(
                "카테고리가 없습니다.\n[+ 카테고리 추가] 버튼으로 생성하세요."
            )
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(
                f"color: {_TEXT3}; font-size: 13px; background: transparent; padding: 40px 0;"
            )
            self._list_layout.insertWidget(0, empty)
            self._file_panel.clear()
            return

        for i, cat in enumerate(cats):
            row = CategoryRow(cat.id, cat.name, cat.color, cat.document_count)
            row.edit_requested.connect(self._edit_category)
            row.delete_requested.connect(self._delete_category)
            row.clicked.connect(self._on_category_clicked)
            if cat.id == self._selected_id:
                row.set_selected(True)
            self._rows[cat.id] = row
            self._list_layout.insertWidget(i, row)

    # ── 카테고리 클릭 핸들러 ─────────────────────────────────────────────────

    def _on_category_clicked(self, cat_id: int, name: str, color: str):
        # 이전 선택 해제
        if self._selected_id is not None and self._selected_id in self._rows:
            self._rows[self._selected_id].set_selected(False)

        if self._selected_id == cat_id:
            # 같은 카테고리를 다시 클릭하면 선택 해제
            self._selected_id = None
            self._file_panel.clear()
            return

        self._selected_id = cat_id
        if cat_id in self._rows:
            self._rows[cat_id].set_selected(True)

        self._file_panel.load_category(cat_id, name, color)

    # ── CRUD ─────────────────────────────────────────────────────────────────

    def _add_category(self):
        dlg = CategoryDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        name, color = dlg.result_data()
        if not name:
            QMessageBox.warning(self, "입력 오류", "카테고리 이름을 입력하세요.")
            return
        try:
            from services.category_service import create_category
            create_category(name, color)
            self.refresh()
            self.categories_changed.emit()
        except Exception as e:
            self._show_error(str(e))

    def _edit_category(self, cat_id: int, name: str, color: str):
        dlg = CategoryDialog(self, name=name, color=color)
        if dlg.exec() != QDialog.Accepted:
            return
        new_name, new_color = dlg.result_data()
        if not new_name:
            QMessageBox.warning(self, "입력 오류", "카테고리 이름을 입력하세요.")
            return
        try:
            from services.category_service import update_category
            update_category(cat_id, new_name, new_color)
            # 편집한 카테고리가 선택 중이면 파일 패널도 갱신
            if self._selected_id == cat_id:
                self._file_panel.load_category(cat_id, new_name, new_color)
            self.refresh()
            self.categories_changed.emit()
        except Exception as e:
            self._show_error(str(e))

    def _delete_category(self, cat_id: int, name: str):
        reply = QMessageBox.question(
            self, "카테고리 삭제",
            f"'{name}' 카테고리를 삭제하시겠습니까?\n"
            "문서의 카테고리 할당만 해제되며, 문서는 삭제되지 않습니다.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            from services.category_service import delete_category
            delete_category(cat_id)
            if self._selected_id == cat_id:
                self._selected_id = None
                self._file_panel.clear()
            self.refresh()
            self.categories_changed.emit()
        except Exception as e:
            self._show_error(str(e))

    # ── 유틸 ─────────────────────────────────────────────────────────────────

    def _show_error(self, msg: str):
        QMessageBox.critical(self, "오류", msg)
