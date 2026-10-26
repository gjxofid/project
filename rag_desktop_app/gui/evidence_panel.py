from typing import List
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QTextEdit, QDialog, QDialogButtonBox, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from schemas import ChunkResult


class EvidencePanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setMaximumWidth(360)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(10)

        # 헤더
        title = QLabel("근거 문서")
        title.setObjectName("section_title")
        layout.addWidget(title)

        hint = QLabel("더블클릭하면 원문 전체를 볼 수 있습니다.")
        hint.setObjectName("hint_label")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #1d2030; max-height: 1px; border: none;")
        layout.addWidget(line)

        # 청크 리스트
        self.chunk_list = QListWidget()
        self.chunk_list.setWordWrap(True)
        self.chunk_list.itemDoubleClicked.connect(self._show_full_text)
        layout.addWidget(self.chunk_list)

    def show_chunks(self, chunks: List[ChunkResult]):
        self.chunk_list.clear()
        self._chunks = chunks

        if not chunks:
            empty = QListWidgetItem("근거 청크 없음")
            empty.setTextAlignment(Qt.AlignCenter)
            empty.setForeground(QColor("#4b5263"))
            empty.setFlags(Qt.NoItemFlags)
            self.chunk_list.addItem(empty)
            return

        for i, chunk in enumerate(chunks, 1):
            score_pct = int(chunk.score * 100)
            preview = chunk.content[:90].replace("\n", " ")
            text = f"#{i}  p.{chunk.page_num}  |  {score_pct}%\n{preview}…"
            item = QListWidgetItem(text)

            # 유사도에 따라 배경 색상 강도 조절
            if chunk.score >= 0.7:
                item.setBackground(QColor(74, 222, 128, 30))    # green
            elif chunk.score >= 0.4:
                item.setBackground(QColor(250, 204, 21, 25))    # yellow
            else:
                item.setBackground(QColor(34, 37, 46, 80))      # muted

            item.setData(256, chunk)
            self.chunk_list.addItem(item)

    def _show_full_text(self, item: QListWidgetItem):
        chunk: ChunkResult = item.data(256)
        if not chunk:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"원문 — 페이지 {chunk.page_num}")
        dialog.setMinimumSize(620, 420)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)

        info = QLabel(f"페이지 {chunk.page_num}  |  유사도 {int(chunk.score * 100)}%")
        info.setObjectName("hint_label")
        layout.addWidget(info)

        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setText(chunk.content)
        layout.addWidget(text_edit)

        btn_box = QDialogButtonBox(QDialogButtonBox.Close)
        btn_box.rejected.connect(dialog.reject)
        layout.addWidget(btn_box)

        dialog.exec()
