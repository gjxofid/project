"""PLAN_13 — 새 파일 만들기 화면.

형식 선택 → 파일 이름 / 제목 / 내용 → 저장 위치 → [파일 만들기].
생성 로직은 core/file_creator.py (Qt 비의존). 이 위젯은 입력·표시만 담당.
"""
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QPlainTextEdit, QFileDialog, QMessageBox, QFrame, QScrollArea,
)
from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices, QStandardItemModel

from core.file_creator import FORMATS, CONTENT_HINTS, formats_by_group, create_file, safe_filename


_EXAMPLES = {
    "문서":   "첫 번째 문단을 적으세요.\n두 번째 문단을 적으세요.",
    "표":     "이름,부서,연락처\n홍길동,기획팀,010-1234-5678",
    "슬라이드": "개요\n- 첫 번째 항목\n- 두 번째 항목\n\n결론\n- 정리할 내용",
    "데이터": "항목 1\n항목 2",
    "코드":   "print(\"hello\")",
    "기타":   "내용을 적으세요.",
}


def _default_dir() -> Path:
    for d in (Path.home() / "Documents", Path.home()):
        if d.is_dir():
            return d
    return Path.home()


class FileCreatorWidget(QWidget):
    status_updated = Signal(str)

    def __init__(self):
        super().__init__()
        self._last_path: Path = None
        self._dir = _default_dir()
        self._setup_ui()
        self._on_format_changed()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        card = QWidget()
        card.setObjectName("section_card")
        card.setMaximumWidth(820)
        form = QVBoxLayout(card)
        form.setContentsMargins(24, 22, 24, 22)
        form.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("새 파일 만들기")
        title.setObjectName("card_title")
        count = QLabel(f"{len(FORMATS)}가지 형식 지원")
        count.setObjectName("card_hint")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(count)
        form.addLayout(header)

        div = QFrame()
        div.setObjectName("divider")
        div.setFrameShape(QFrame.HLine)
        form.addWidget(div)

        # 형식 (그룹 머리글은 선택 불가 항목)
        form.addWidget(self._label("파일 종류"))
        self.format_combo = QComboBox()
        self.format_combo.setMaxVisibleItems(20)
        model: QStandardItemModel = self.format_combo.model()
        for group, fmts in formats_by_group():
            self.format_combo.addItem(f"── {group} ──")
            model.item(self.format_combo.count() - 1).setEnabled(False)
            for f in fmts:
                self.format_combo.addItem(f"   {f.label}  (.{f.ext})", f.ext)
        self.format_combo.setCurrentIndex(self.format_combo.findData("pdf"))
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        form.addWidget(self.format_combo)

        form.addWidget(self._label("파일 이름"))
        name_row = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("새 파일")
        self.ext_lbl = QLabel(".pdf")
        self.ext_lbl.setStyleSheet("color: #7A6E64; font-size: 13px; background: transparent;")
        name_row.addWidget(self.name_edit, stretch=1)
        name_row.addWidget(self.ext_lbl)
        form.addLayout(name_row)

        form.addWidget(self._label("제목"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("문서 맨 위 제목 · 시트 이름 · 표지 슬라이드 (비워도 됨)")
        form.addWidget(self.title_edit)

        content_head = QHBoxLayout()
        content_head.addWidget(self._label("내용"))
        content_head.addStretch()
        self.hint_lbl = QLabel("")
        self.hint_lbl.setObjectName("card_hint")
        self.hint_lbl.setWordWrap(True)
        form.addLayout(content_head)
        form.addWidget(self.hint_lbl)
        self.body_edit = QPlainTextEdit()
        self.body_edit.setMinimumHeight(220)
        self.body_edit.setStyleSheet(
            "QPlainTextEdit { background: #FDFBF7; border: 1px solid #D4C9B5; border-radius: 8px;"
            "padding: 10px; color: #3D3530; }"
        )
        form.addWidget(self.body_edit)

        form.addWidget(self._label("저장 위치"))
        dir_row = QHBoxLayout()
        self.dir_edit = QLineEdit(str(self._dir))
        self.dir_edit.setReadOnly(True)
        change = QPushButton("변경…")
        change.setObjectName("action_btn")
        change.setCursor(Qt.PointingHandCursor)
        change.clicked.connect(self._choose_dir)
        dir_row.addWidget(self.dir_edit, stretch=1)
        dir_row.addWidget(change)
        form.addLayout(dir_row)

        form.addSpacing(6)
        btn_row = QHBoxLayout()
        self.create_btn = QPushButton("＋   파일 만들기")
        self.create_btn.setObjectName("action_btn_primary")
        self.create_btn.setFixedHeight(42)
        self.create_btn.setCursor(Qt.PointingHandCursor)
        self.create_btn.clicked.connect(self._on_create)
        btn_row.addWidget(self.create_btn)
        btn_row.addStretch()
        form.addLayout(btn_row)

        # 결과
        self.result_box = QWidget()
        self.result_box.setStyleSheet("background: transparent;")
        rb = QHBoxLayout(self.result_box)
        rb.setContentsMargins(0, 6, 0, 0)
        self.result_lbl = QLabel("")
        self.result_lbl.setWordWrap(True)
        self.result_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.result_lbl.setStyleSheet("color: #2d8a50; font-size: 12px; background: transparent;")
        open_btn = QPushButton("열기")
        open_btn.setObjectName("action_btn")
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.clicked.connect(lambda: self._open(self._last_path))
        folder_btn = QPushButton("폴더 열기")
        folder_btn.setObjectName("action_btn")
        folder_btn.setCursor(Qt.PointingHandCursor)
        folder_btn.clicked.connect(lambda: self._open(self._last_path.parent))
        rb.addWidget(self.result_lbl, stretch=1)
        rb.addWidget(open_btn)
        rb.addWidget(folder_btn)
        self.result_box.setVisible(False)
        form.addWidget(self.result_box)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(card, 100)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch()

    @staticmethod
    def _label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #7A6E64; font-size: 12px; font-weight: bold; background: transparent;")
        return lbl

    # ── 동작 ────────────────────────────────────────────────────────────────

    def _current_ext(self) -> str:
        return self.format_combo.currentData() or "txt"

    def _on_format_changed(self, *args):
        fmt = FORMATS[self._current_ext()]
        self.ext_lbl.setText(f".{fmt.ext}")
        self.hint_lbl.setText(CONTENT_HINTS[fmt.group])
        self.body_edit.setPlaceholderText(_EXAMPLES[fmt.group])

    def _choose_dir(self):
        chosen = QFileDialog.getExistingDirectory(self, "저장 위치 선택", str(self._dir))
        if chosen:
            self._dir = Path(chosen)
            self.dir_edit.setText(chosen)

    def _on_create(self):
        ext = self._current_ext()
        name = self.name_edit.text() or self.title_edit.text()
        target = self._dir / safe_filename(name, ext)
        overwrite = False
        if target.exists():
            ok = QMessageBox.question(self, "파일 덮어쓰기", f"'{target.name}' 파일이 이미 있습니다. 덮어쓸까요?")
            if ok != QMessageBox.Yes:
                return
            overwrite = True
        try:
            path = create_file(self._dir, name, ext, self.title_edit.text(), self.body_edit.toPlainText(),
                               overwrite=overwrite)
        except Exception as exc:
            QMessageBox.warning(self, "파일 만들기 실패", str(exc))
            self.status_updated.emit("파일 만들기 실패")
            return
        self._last_path = path
        self.result_lbl.setText(f"✓  저장됨: {path}")
        self.result_box.setVisible(True)
        self.status_updated.emit(f"새 파일: {path.name}")

    @staticmethod
    def _open(path: Path):
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
