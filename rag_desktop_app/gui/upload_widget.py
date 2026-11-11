"""
일반 문서 업로드 위젯 — 드래그 앤 드롭 + 파일 선택 지원

개선 사항:
  - 업로드/청킹/임베딩/인덱싱 진행률을 애니메이션 진행바로 실시간 표시
  - 드롭존 호버 전환을 QVariantAnimation으로 부드럽게 보간
  - 처리 카드는 QGraphicsOpacityEffect + QPropertyAnimation으로 페이드 인/아웃

업로드 시 원본 파일을 시스템 저장소로 이동(삭제)합니다.
"""
import os
from collections import deque
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel,
    QMessageBox, QFileDialog, QDialog, QHBoxLayout,
)
from PySide6.QtCore import (
    Signal, Qt, QEasingCurve, QVariantAnimation, QTimer,
)
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QColor

from config import SUPPORTED_EXTENSIONS, MAX_FILE_SIZE_MB
from gui.workers import DocumentProcessWorker
from gui import icons
from gui.animated_progress import ProcessingCard
from services.document_service import save_document


DROP_ZONE_STYLE_TEMPLATE = """
    QWidget#drop_zone {{
        background-color: {bg};
        border: 2px dashed {border};
        border-radius: 14px;
    }}
"""

# 상태 → 색상
_COLORS_DEFAULT = {"bg": QColor("#FFFFFF"), "border": QColor("#CED6DF")}
_COLORS_HOVER = {"bg": QColor("#E1E7EE"), "border": QColor("#2F5D8A")}


class MoveConfirmDialog(QDialog):
    """파일 이동 확인 다이얼로그"""

    def __init__(self, filename: str, file_size_mb: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("파일 이동 확인")
        self.setFixedSize(420, 230)
        self.setStyleSheet("""
            QDialog { background: #F5F7F9; }
            QLabel { background: transparent; color: #1C2633; }
            QPushButton { border-radius: 8px; padding: 9px 18px; font-size: 13px; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 20)
        layout.setSpacing(14)

        # 헤더
        icon_row = QHBoxLayout()
        icon = QLabel("📄")
        icon.setStyleSheet("font-size: 26px; background: transparent;")
        title = QLabel("파일 이동 확인")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #1C2633; background: transparent;")
        icon_row.addWidget(icon)
        icon_row.addWidget(title)
        icon_row.addStretch()
        layout.addLayout(icon_row)

        # 파일 정보
        name_lbl = QLabel(filename[:55] + "…" if len(filename) > 55 else filename)
        name_lbl.setStyleSheet("font-size: 13px; color: #2F5D8A; background: transparent;")
        layout.addWidget(name_lbl)

        size_lbl = QLabel(f"크기: {file_size_mb:.1f} MB")
        size_lbl.setStyleSheet("font-size: 12px; color: #556170; background: transparent;")
        layout.addWidget(size_lbl)

        # 안내 메시지
        msg = QLabel(
            "이 파일은 DocuSearch AI 저장소로 이동됩니다.\n"
            "원본 위치에서는 삭제됩니다."
        )
        msg.setStyleSheet("font-size: 12px; color: #556170; background: transparent;")
        msg.setWordWrap(True)
        layout.addWidget(msg)

        # 버튼
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        cancel_btn = QPushButton("취소")
        cancel_btn.setStyleSheet(
            "background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 8px; padding: 9px 18px; font-size: 13px;"
        )
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        ok_btn = QPushButton("이동하여 업로드")
        ok_btn.setStyleSheet(
            "background: #2F5D8A; color: #fff; border-radius: 8px;"
            "padding: 9px 18px; font-size: 13px; font-weight: bold;"
        )
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)


class UploadWidget(QWidget):
    document_uploaded = Signal(int)
    processing_finished = Signal(int)
    status_updated = Signal(str)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self._worker: DocumentProcessWorker | None = None
        self._queue: deque[str] = deque()   # 대기 중인 파일 경로
        self._hover_anim: QVariantAnimation | None = None
        self._current_bg = QColor(_COLORS_DEFAULT["bg"])
        self._current_border = QColor(_COLORS_DEFAULT["border"])
        self._setup_ui()
        self._apply_drop_zone_style(self._current_bg, self._current_border)

    # ── UI ──
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 드롭존
        self.drop_zone = QWidget()
        self.drop_zone.setObjectName("drop_zone")
        self.drop_zone.setFixedHeight(168)

        dz_layout = QVBoxLayout(self.drop_zone)
        dz_layout.setAlignment(Qt.AlignCenter)
        dz_layout.setSpacing(10)

        icon = QLabel()
        icon.setPixmap(icons.pixmap("upload", "#5F6B79", 28))
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("background: transparent;")
        dz_layout.addWidget(icon)

        self.upload_btn = QPushButton("문서 업로드")
        self.upload_btn.setObjectName("action_btn_primary")
        self.upload_btn.setFixedSize(160, 38)
        self.upload_btn.setCursor(Qt.PointingHandCursor)
        self.upload_btn.clicked.connect(self.open_file_dialog)
        dz_layout.addWidget(self.upload_btn, alignment=Qt.AlignCenter)

        hint = QLabel("또는 PDF · DOCX 파일을 여기에 드래그하세요")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color: #5F6B79; font-size: 13px; background: transparent;")
        dz_layout.addWidget(hint)

        move_note = QLabel("업로드 시 원본 파일은 이 앱으로 이동됩니다")
        move_note.setAlignment(Qt.AlignCenter)
        move_note.setStyleSheet("color: #8D98A5; font-size: 12px; background: transparent;")
        dz_layout.addWidget(move_note)

        layout.addWidget(self.drop_zone)

        # 처리 카드 (기본 숨김)
        self.processing_card = ProcessingCard(self)
        layout.addWidget(self.processing_card)

        # 대기열 안내 (여러 파일 동시 드롭 대응)
        self.queue_hint = QLabel("")
        self.queue_hint.setAlignment(Qt.AlignCenter)
        self.queue_hint.setStyleSheet(
            "color: #5F6B79; font-size: 11px; background: transparent;"
        )
        self.queue_hint.setVisible(False)
        layout.addWidget(self.queue_hint)

    # ── 드롭존 스타일 애니메이션 ──
    def _apply_drop_zone_style(self, bg: QColor, border: QColor):
        self._current_bg = QColor(bg)
        self._current_border = QColor(border)
        self.drop_zone.setStyleSheet(
            DROP_ZONE_STYLE_TEMPLATE.format(bg=bg.name(), border=border.name())
        )

    def _animate_drop_zone_to(self, target_bg: QColor, target_border: QColor):
        start_bg = QColor(self._current_bg)
        start_border = QColor(self._current_border)

        if self._hover_anim is not None:
            self._hover_anim.stop()

        anim = QVariantAnimation(self)
        anim.setDuration(180)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)

        def _on_value(v):
            t = float(v)
            bg = QColor(
                int(start_bg.red()   + (target_bg.red()   - start_bg.red())   * t),
                int(start_bg.green() + (target_bg.green() - start_bg.green()) * t),
                int(start_bg.blue()  + (target_bg.blue()  - start_bg.blue())  * t),
            )
            bd = QColor(
                int(start_border.red()   + (target_border.red()   - start_border.red())   * t),
                int(start_border.green() + (target_border.green() - start_border.green()) * t),
                int(start_border.blue()  + (target_border.blue()  - start_border.blue())  * t),
            )
            self._apply_drop_zone_style(bg, bd)

        anim.valueChanged.connect(_on_value)
        anim.start()
        self._hover_anim = anim

    # ── 파일 선택 / 드롭 ──
    def open_file_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "문서 선택", "", "문서 파일 (*.pdf *.docx)"
        )
        for f in files or []:
            self._confirm_and_process(f)

    def _confirm_and_process(self, file_path: str):
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            QMessageBox.warning(self, "지원하지 않는 형식", f"{ext} 파일은 지원하지 않습니다.")
            return

        try:
            size_bytes = os.path.getsize(file_path)
        except OSError as e:
            QMessageBox.critical(self, "파일 오류", str(e))
            return

        size_mb = size_bytes / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            QMessageBox.warning(self, "파일 크기 초과", f"최대 {MAX_FILE_SIZE_MB}MB만 지원합니다.")
            return

        filename = Path(file_path).name
        dlg = MoveConfirmDialog(filename, size_mb, self)
        if dlg.exec() != QDialog.Accepted:
            return

        # 이미 처리 중이거나 대기열이 있으면 적재, 아니면 즉시 처리
        if self._queue or (self._worker is not None and self._worker.isRunning()):
            self._queue.append(file_path)
            self._update_queue_hint()
        else:
            self._process_file(file_path)

    def _update_queue_hint(self):
        n = len(self._queue)
        if n > 0:
            self.queue_hint.setText(f"대기 중 {n}개 — 현재 파일 완료 후 자동 처리됩니다")
            self.queue_hint.setVisible(True)
        else:
            self.queue_hint.setVisible(False)

    def _process_file(self, file_path: str):
        filename = Path(file_path).name

        # 카드 표시 (페이드 인 + 불확정 모드)
        self.processing_card.start(filename)
        self.processing_card.update_stage("save")
        self.processing_card.update_percent(5.0)

        # ① 파일 저장 (동기) — 이 단계는 매우 빠르므로 UI 블로킹 수용
        try:
            doc = save_document(file_path, move=True)
        except Exception as e:
            self.processing_card.mark_error(str(e))
            QMessageBox.critical(self, "업로드 실패", str(e))
            self._advance_queue()
            return

        self.document_uploaded.emit(doc.id)
        self.status_updated.emit(f"업로드: {filename}")

        # ② 처리 워커 시작
        self._worker = DocumentProcessWorker(doc.id)
        self._worker.progress.connect(self.status_updated)
        # 진행률/단계 → 카드 업데이트
        self._worker.stage.connect(self._on_stage)
        self._worker.percent.connect(self.processing_card.update_percent)
        self._worker.finished.connect(self.processing_finished)
        self._worker.finished.connect(self._on_finished)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_stage(self, stage_key: str):
        self.processing_card.update_stage(stage_key)

    def _on_finished(self, doc_id: int):
        self.status_updated.emit("처리 완료 ✓")
        self.processing_card.mark_done()
        # 큐에 쌓인 다음 파일 처리
        QTimer.singleShot(400, self._advance_queue)

    def _on_error(self, msg: str):
        self.status_updated.emit(f"오류: {msg}")
        self.processing_card.mark_error(msg)
        QMessageBox.critical(self, "처리 실패", f"문서 처리 중 오류가 발생했습니다.\n\n{msg}")
        QTimer.singleShot(400, self._advance_queue)

    def _advance_queue(self):
        if self._queue:
            nxt = self._queue.popleft()
            self._update_queue_hint()
            self._process_file(nxt)
        else:
            self._update_queue_hint()

    # ── 드래그 앤 드롭 ──
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            self._animate_drop_zone_to(_COLORS_HOVER["bg"], _COLORS_HOVER["border"])
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self._animate_drop_zone_to(_COLORS_DEFAULT["bg"], _COLORS_DEFAULT["border"])

    def dropEvent(self, event: QDropEvent):
        self._animate_drop_zone_to(_COLORS_DEFAULT["bg"], _COLORS_DEFAULT["border"])
        for url in event.mimeData().urls():
            self._confirm_and_process(url.toLocalFile())
