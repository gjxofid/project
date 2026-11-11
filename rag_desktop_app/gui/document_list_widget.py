from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QMenu, QDialog, QScrollArea, QFrame,
    QFileDialog
)
from PySide6.QtCore import Signal, Qt
from collections import deque
from gui.workers import DocumentProcessWorker
from services.document_service import get_all_documents, get_document, reset_for_reprocess
import subprocess
import shutil
import os

# 상태 → (한국어 레이블, 색상, 배경색)
STATUS_INFO = {
    "READY":      ("● 검색 가능", "#3B7D5E", "#E2F1EA"),
    "PROCESSING": ("● 처리 중",     "#B9771F", "#F8EBD8"),
    "FAILED":     ("● 실패",        "#B5473C", "#F7E1DE"),
    "UPLOADED":   ("● 대기 중",     "#5F6B79", "#FFFFFF"),
}

FILE_TYPE_STYLE = (
    "background: #E1E7EE; color: #2F5D8A; font-size: 9px; font-weight: bold;"
    "border-radius: 7px; border: 1px solid #CED6DF;"
)


class DocumentRow(QWidget):
    """문서 목록 한 행 — 파일 타입 배지, 이름, 상태, 청크 수, 카테고리"""

    delete_requested = Signal(int, str)        # doc_id, filename
    assign_cat_requested = Signal(int, str)    # doc_id, filename
    open_original_requested = Signal(int, str) # doc_id, filename
    export_requested = Signal(int, str)        # doc_id, filename
    reprocess_requested = Signal(int)          # doc_id

    def __init__(self, doc, cats: list, parent=None):
        super().__init__(parent)
        self._doc_id = doc.id
        self._filename = doc.filename
        self._stored_path = getattr(doc, "stored_path", None)
        self.setFixedHeight(58)
        self.setObjectName("doc_row")
        self.setAttribute(Qt.WA_StyledBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 8, 10, 8)
        layout.setSpacing(12)

        # 인덱스 탭 — 첫 카테고리 색 (없으면 회색)
        tab = QFrame()
        tab.setFixedWidth(4)
        tab_color = cats[0].color if cats else "#C5CFDA"
        tab.setStyleSheet(
            f"background: {tab_color}; border: none;"
            "border-top-right-radius: 2px; border-bottom-right-radius: 2px;"
        )
        layout.addWidget(tab)

        # 파일 타입 배지
        ext = doc.filename.rsplit(".", 1)[-1].upper() if "." in doc.filename else "???"
        type_badge = QLabel(ext[:4])
        type_badge.setFixedSize(38, 30)
        type_badge.setAlignment(Qt.AlignCenter)
        type_badge.setStyleSheet(FILE_TYPE_STYLE)
        layout.addWidget(type_badge)

        # 중앙: 파일명 + 카테고리
        center = QVBoxLayout()
        center.setSpacing(2)

        name = doc.filename if len(doc.filename) <= 38 else doc.filename[:36] + "…"
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet(
            "color: #1C2633; font-size: 13px; font-weight: bold; background: transparent;"
        )
        center.addWidget(name_lbl)

        if cats:
            cat_row = QHBoxLayout()
            cat_row.setSpacing(4)
            cat_row.setContentsMargins(0, 0, 0, 0)
            for cat in cats[:3]:
                chip = QLabel(cat.name)
                chip.setStyleSheet(
                    f"color: {cat.color}; background: transparent;"
                    "font-size: 10px; border-radius: 3px;"
                )
                cat_row.addWidget(chip)
            cat_row.addStretch()
            cat_widget = QWidget()
            cat_widget.setStyleSheet("background: transparent;")
            cat_widget.setLayout(cat_row)
            center.addWidget(cat_widget)

        layout.addLayout(center, stretch=1)


        # 상태 배지
        label, color, bg = STATUS_INFO.get(doc.status, ("● 알 수 없음", "#5F6B79", "#FFFFFF"))
        status_lbl = QLabel(label)
        status_lbl.setFixedHeight(24)
        status_lbl.setStyleSheet(
            f"color: {color}; background: {bg}; border-radius: 12px;"
            "padding: 0px 10px; font-size: 12px; font-weight: bold;"
        )
        layout.addWidget(status_lbl, alignment=Qt.AlignVCenter)

        # 컨텍스트 메뉴 버튼
        more_btn = QPushButton("···")
        more_btn.setFixedSize(32, 32)
        more_btn.setToolTip("더 보기")
        more_btn.setStyleSheet(
            "QPushButton { background: #F5F7F9; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 16px; font-size: 14px; font-weight: bold; padding: 0px; }"
            "QPushButton:hover { background: #E1E7EE; }"
        )
        more_btn.setCursor(Qt.PointingHandCursor)
        more_btn.clicked.connect(self._show_menu)
        layout.addWidget(more_btn)

    def _show_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #F5F7F9; border: 1px solid #CED6DF; border-radius: 8px; padding: 4px; }"
            "QMenu::item { color: #1C2633; padding: 7px 18px; border-radius: 6px; font-size: 13px; }"
            "QMenu::item:selected { background: #2F5D8A; }"
        )
        open_action   = menu.addAction("📂  원본 파일 열기")
        export_action = menu.addAction("💾  파일 내보내기")
        menu.addSeparator()
        assign_action = menu.addAction("🏷  카테고리 할당")
        reprocess_action = menu.addAction("🔄  다시 처리")
        menu.addSeparator()
        delete_action = menu.addAction("🗑  삭제")
        action = menu.exec(self.mapToGlobal(self.rect().bottomRight()))
        if action == delete_action:
            self.delete_requested.emit(self._doc_id, self._filename)
        elif action == assign_action:
            self.assign_cat_requested.emit(self._doc_id, self._filename)
        elif action == open_action:
            self.open_original_requested.emit(self._doc_id, self._filename)
        elif action == export_action:
            self.export_requested.emit(self._doc_id, self._filename)
        elif action == reprocess_action:
            self.reprocess_requested.emit(self._doc_id)


class DocumentListWidget(QWidget):
    document_selected = Signal(int)
    document_deleted = Signal()
    documents_changed = Signal()   # 다시 처리 끝 — 대시보드 숫자 갱신용

    def __init__(self):
        super().__init__()
        self._reprocess_queue: deque = deque()
        self._reprocess_worker = None
        self._reprocess_current = None   # 지금 처리 중인 문서 — 같은 문서를 또 넣지 않게
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        # 상단: 다시 처리 상태 · 전체 다시 처리 버튼
        header = QHBoxLayout()
        self._reprocess_status = QLabel("")
        self._reprocess_status.setStyleSheet("color: #5F6B79; font-size: 12px; background: transparent;")
        header.addWidget(self._reprocess_status, stretch=1)
        self._reprocess_all_btn = QPushButton("모든 문서 다시 처리")
        self._reprocess_all_btn.setFixedHeight(30)
        self._reprocess_all_btn.setToolTip("새 검색 방식으로 모든 문서를 다시 나누고 색인합니다")
        self._reprocess_all_btn.setCursor(Qt.PointingHandCursor)
        self._reprocess_all_btn.setStyleSheet(
            "QPushButton { background: #F5F7F9; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 15px; font-size: 12px; padding: 0px 14px; }"
            "QPushButton:hover { background: #E1E7EE; }"
            "QPushButton:disabled { color: #A3ADB8; }"
        )
        self._reprocess_all_btn.clicked.connect(self._reprocess_all)
        header.addWidget(self._reprocess_all_btn)
        outer.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(6)
        self._list_layout.addStretch()

        scroll.setWidget(self._container)
        outer.addWidget(scroll)

    def refresh(self, *args):
        # 기존 행 제거 (stretch 제외)
        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        docs = get_all_documents()

        if not docs:
            empty = QLabel("업로드된 문서가 없습니다")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(
                "color: #5F6B79; font-size: 13px; background: transparent; padding: 40px 0;"
            )
            self._list_layout.insertWidget(0, empty)
            return

        for i, doc in enumerate(docs):
            try:
                from services.category_service import get_categories_for_document
                cats = get_categories_for_document(doc.id)
            except Exception:
                cats = []

            row = DocumentRow(doc, cats)
            row.delete_requested.connect(self._delete_document)
            row.assign_cat_requested.connect(self._assign_categories)
            row.open_original_requested.connect(self._open_original)
            row.export_requested.connect(self._export_file)
            row.reprocess_requested.connect(self._enqueue_reprocess)
            # 더블클릭으로 원본 열기
            row.mouseDoubleClickEvent = lambda e, d=doc: self._open_original(d.id, d.filename)
            self._list_layout.insertWidget(i, row)

    # ── 다시 처리 (청크·색인을 새로 만든다 — 청커·임베더가 바뀐 뒤 기존 문서에 적용) ──

    def _reprocess_all(self):
        docs = get_all_documents()
        if not docs:
            return
        reply = QMessageBox.question(
            self, "모든 문서 다시 처리",
            f"문서 {len(docs)}개를 다시 처리합니다.\n"
            "저장된 요약은 지워지고, 처리하는 동안 그 문서는 검색되지 않아요.\n계속할까요?",
        )
        if reply != QMessageBox.Yes:
            return
        for d in docs:
            self._enqueue_reprocess(d.id)

    def _enqueue_reprocess(self, doc_id: int):
        if doc_id in self._reprocess_queue or doc_id == self._reprocess_current:
            return
        self._reprocess_queue.append(doc_id)
        if self._reprocess_worker is None:
            self._next_reprocess()

    def _next_reprocess(self, *_):
        if self._reprocess_worker is not None:
            # finished 시그널은 run() 이 끝나기 직전에 온다 — 스레드가 실제로 끝난 뒤 참조를 놓는다
            self._reprocess_worker.wait(5000)
            self._reprocess_worker = None
            self._reprocess_current = None

        while self._reprocess_queue:
            doc_id = self._reprocess_queue.popleft()
            try:
                if get_document(doc_id).status == "PROCESSING":
                    continue                     # 업로드 탭에서 처리 중인 문서는 건드리지 않는다
                reset_for_reprocess(doc_id)
            except Exception as exc:
                QMessageBox.warning(self, "다시 처리 실패", str(exc))
                continue
            self._reprocess_status.setText(f"다시 처리 중… (남은 문서 {len(self._reprocess_queue) + 1}개)")
            self._reprocess_all_btn.setEnabled(False)
            self.refresh()
            worker = DocumentProcessWorker(doc_id)
            worker.finished.connect(self._next_reprocess)
            worker.error_occurred.connect(self._next_reprocess)   # 실패 사유는 문서에 FAILED 로 남는다
            self._reprocess_worker = worker
            self._reprocess_current = doc_id
            worker.start()
            return

        self._reprocess_status.setText("")
        self._reprocess_all_btn.setEnabled(True)
        self.refresh()
        self.documents_changed.emit()

    def _delete_document(self, doc_id: int, doc_name: str):
        reply = QMessageBox.question(
            self, "문서 삭제",
            f"'{doc_name}' 을(를) 삭제하시겠습니까?\n파일, 인덱스, DB 레코드가 모두 삭제됩니다.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            from services.document_service import delete_document
            delete_document(doc_id)
            self.refresh()
            self.document_deleted.emit()
        except Exception as e:
            QMessageBox.critical(self, "삭제 실패", str(e))

    def _open_original(self, doc_id: int, doc_name: str):
        """stored_path 경로의 원본 파일을 macOS 기본 앱으로 열기."""
        try:
            from services.document_service import get_document
            doc = get_document(doc_id)
            path = doc.stored_path
        except Exception as e:
            QMessageBox.critical(self, "오류", f"문서 정보를 불러올 수 없습니다:\n{e}")
            return

        if not path or not os.path.exists(path):
            QMessageBox.warning(
                self, "파일 없음",
                f"저장된 파일을 찾을 수 없습니다.\n경로: {path}"
            )
            return

        try:
            subprocess.run(["open", path], check=True)
        except Exception as e:
            QMessageBox.critical(self, "열기 실패", f"파일을 열 수 없습니다:\n{e}")

    def _export_file(self, doc_id: int, doc_name: str):
        """stored_path 파일을 사용자가 선택한 위치로 복사."""
        try:
            from services.document_service import get_document
            doc = get_document(doc_id)
            src_path = doc.stored_path
        except Exception as e:
            QMessageBox.critical(self, "오류", f"문서 정보를 불러올 수 없습니다:\n{e}")
            return

        if not src_path or not os.path.exists(src_path):
            QMessageBox.warning(self, "파일 없음", f"저장된 파일을 찾을 수 없습니다.\n경로: {src_path}")
            return

        # 저장 위치 선택
        dest_path, _ = QFileDialog.getSaveFileName(
            self,
            "파일 내보내기",
            os.path.join(os.path.expanduser("~"), "Desktop", doc_name),
            "모든 파일 (*)",
        )
        if not dest_path:
            return  # 취소

        try:
            shutil.copy2(src_path, dest_path)
            QMessageBox.information(
                self, "내보내기 완료",
                f"파일이 저장됐습니다:\n{dest_path}"
            )
        except Exception as e:
            QMessageBox.critical(self, "내보내기 실패", str(e))

    def _assign_categories(self, doc_id: int, doc_name: str):
        try:
            from services.category_service import get_all_categories, get_categories_for_document, assign_categories
            from PySide6.QtWidgets import QCheckBox, QDialogButtonBox
            all_cats = get_all_categories()
            if not all_cats:
                QMessageBox.information(self, "카테고리 없음", "먼저 카테고리를 생성해 주세요.")
                return
            current_ids = {c.id for c in get_categories_for_document(doc_id)}
        except Exception as e:
            QMessageBox.critical(self, "오류", str(e))
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(f"카테고리 할당 — {doc_name[:30]}")
        dlg.setMinimumWidth(280)
        dlg.setStyleSheet(
            "QDialog { background: #FFFFFF; }"
            "QLabel { color: #1C2633; background: transparent; }"
            "QCheckBox { color: #1C2633; font-size: 13px; background: transparent; padding: 4px 0; }"
            "QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #CED6DF;"
            "  border-radius: 4px; background: #F5F7F9; }"
            "QCheckBox::indicator:checked { background: #2F5D8A; border-color: #2F5D8A; }"
        )
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(8)

        checkboxes = []
        for cat in all_cats:
            cb = QCheckBox(cat.name)
            cb.setChecked(cat.id in current_ids)
            # 카테고리 색상 도트
            cb.setStyleSheet(
                f"QCheckBox {{ color: {cat.color}; font-size: 13px; background: transparent; padding: 4px 0; }}"
                "QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #CED6DF;"
                "  border-radius: 4px; background: #F5F7F9; }"
                "QCheckBox::indicator:checked { background: #2F5D8A; border-color: #2F5D8A; }"
            )
            cb.setProperty("cat_id", cat.id)
            layout.addWidget(cb)
            checkboxes.append(cb)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("확인")
        buttons.button(QDialogButtonBox.Cancel).setText("취소")
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)

        if dlg.exec() != QDialog.Accepted:
            return

        selected_ids = [cb.property("cat_id") for cb in checkboxes if cb.isChecked()]
        try:
            assign_categories(doc_id, selected_ids)
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self, "할당 실패", str(e))
