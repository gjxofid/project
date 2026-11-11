"""
드라이브 위젯 — USB / 외장 드라이브 탐색 및 RAG 가져오기

기능:
  • USB·외장 드라이브 자동 감지 (연결 시 즉시 사이드바에 표시)
  • 드라이브 내 폴더/파일 탐색 (더블클릭으로 진입, 뒤로가기 지원)
  • PDF·DOCX 파일 선택 → DocuSearch AI 로 가져오기 (복사 + 파이프라인)
  • 드라이브 용량 표시 (사용 중 / 전체)
  • 연결 해제 시 목록 자동 갱신
"""
from __future__ import annotations

import shutil
from collections import deque
from pathlib import Path
from typing import Optional

from PySide6.QtCore import (
    Qt, Signal, QTimer, QFileSystemWatcher, QThread,
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QMessageBox, QSplitter, QProgressBar,
    QTabWidget, QFileDialog,
)

from config import SUPPORTED_EXTENSIONS, MAX_FILE_SIZE_MB
from gui.hover_fx import add_hover_lift
from gui.workers import DocumentProcessWorker
from services.document_service import get_all_documents, save_document

# ── macOS 시스템 볼륨 제외 목록 ──────────────────────────────────────
_EXCLUDED_PATHS = frozenset({
    "/", "/System/Volumes/Data", "/System/Volumes/Preboot",
    "/System/Volumes/Recovery", "/System/Volumes/VM",
    "/System/Volumes/Update", "/private/var/vm",
})
_EXCLUDED_PREFIXES = ("/System/Volumes/", "/private/")


# ══════════════════════════════════════════════════════════════════
#  유틸
# ══════════════════════════════════════════════════════════════════

def _fmt_bytes(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def _get_external_volumes() -> list:
    """외장 드라이브 QStorageInfo 목록 반환 (macOS /Volumes/ 기준)"""
    try:
        from PySide6.QtCore import QStorageInfo
        result = []
        for vol in QStorageInfo.mountedVolumes():
            path = vol.rootPath()
            if not path.startswith("/Volumes/"):
                continue
            if path in _EXCLUDED_PATHS:
                continue
            if any(path.startswith(p) for p in _EXCLUDED_PREFIXES):
                continue
            if not vol.isReady():
                continue
            result.append(vol)
        return result
    except Exception:
        return []


# ══════════════════════════════════════════════════════════════════
#  드라이브 카드 (왼쪽 패널)
# ══════════════════════════════════════════════════════════════════

class DriveCard(QWidget):
    """드라이브 목록 한 행"""
    clicked = Signal(str)   # root_path

    def __init__(self, vol, active: bool = False, parent=None):
        super().__init__(parent)
        self._path = vol.rootPath()
        self._active = active
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(72)
        add_hover_lift(self, pressable=True)
        self._build(vol)
        self._set_active(active)

    def _build(self, vol):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)

        # 드라이브 이름
        name = vol.name() or Path(self._path).name or "외장 드라이브"
        row1 = QHBoxLayout()
        row1.setSpacing(8)

        icon = QLabel("💾")
        icon.setStyleSheet("font-size: 18px; background: transparent;")
        row1.addWidget(icon)

        name_lbl = QLabel(name[:28])
        name_lbl.setStyleSheet(
            "font-size: 13px; font-weight: bold; color: #1C2633; background: transparent;"
        )
        row1.addWidget(name_lbl, stretch=1)

        # 파일 시스템 타입 배지
        fs = vol.fileSystemType().data().decode("utf-8", errors="ignore").upper()[:6]
        if fs:
            fs_badge = QLabel(fs)
            fs_badge.setStyleSheet(
                "background: #FFFFFF; color: #2F5D8A; font-size: 9px; font-weight: bold;"
                "border-radius: 4px; padding: 1px 5px;"
            )
            row1.addWidget(fs_badge)
        layout.addLayout(row1)

        # 용량 바 (MB 단위로 변환 — bytes 그대로 넘기면 Qt int 오버플로우)
        total = vol.bytesTotal()
        free  = vol.bytesAvailable()
        used  = total - free
        total_mb = max(int(total // (1024 * 1024)), 1)
        used_mb  = int(used  // (1024 * 1024))

        row2 = QHBoxLayout()
        row2.setSpacing(6)

        bar = QProgressBar()
        bar.setFixedHeight(4)
        bar.setRange(0, total_mb)
        bar.setValue(used_mb)
        bar.setTextVisible(False)
        bar.setStyleSheet(
            "QProgressBar { background: #CED6DF; border-radius: 2px; border: none; }"
            "QProgressBar::chunk { background: #2F5D8A; border-radius: 2px; }"
        )
        row2.addWidget(bar, stretch=1)

        size_lbl = QLabel(f"{_fmt_bytes(used)} / {_fmt_bytes(total)}")
        size_lbl.setStyleSheet("font-size: 10px; color: #5F6B79; background: transparent;")
        row2.addWidget(size_lbl)
        layout.addLayout(row2)

    def _set_active(self, active: bool):
        self._active = active
        bg = "#E1E7EE" if active else "#FFFFFF"
        bd = "#2F5D8A" if active else "#CED6DF"
        self.setStyleSheet(
            f"DriveCard {{ background: {bg}; border-radius: 10px;"
            f"  border: 1px solid {bd}; }}"
            f"DriveCard:hover {{ background: #DCE2E8; border-color: #2F5D8A; }}"
        )

    def set_active(self, v: bool):
        self._set_active(v)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._path)


# ══════════════════════════════════════════════════════════════════
#  파일 행 (오른쪽 패널)
# ══════════════════════════════════════════════════════════════════

class FileRow(QWidget):
    """파일/폴더 한 행"""
    folder_clicked   = Signal(str)   # path
    file_toggled     = Signal(str, bool)  # path, selected

    _SUPPORTED_EXT = {e.lower() for e in SUPPORTED_EXTENSIONS}

    def __init__(self, path: Path, selected: bool = False, parent=None):
        super().__init__(parent)
        self._path      = path
        self._is_dir    = path.is_dir()
        self._selected  = selected
        self._supported = (not self._is_dir) and (path.suffix.lower() in self._SUPPORTED_EXT)
        self.setFixedHeight(48)
        self.setCursor(Qt.PointingHandCursor if (self._is_dir or self._supported) else Qt.ArrowCursor)
        self._build()
        self._update_style()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(10)

        # 아이콘
        if self._is_dir:
            icon_text = "📁"
        elif self._path.suffix.lower() == ".pdf":
            icon_text = "📄"
        elif self._path.suffix.lower() in (".doc", ".docx"):
            icon_text = "📝"
        else:
            icon_text = "📎"

        icon = QLabel(icon_text)
        icon.setStyleSheet("font-size: 16px; background: transparent;")
        layout.addWidget(icon)

        # 이름
        name = self._path.name
        display = (name[:42] + "…") if len(name) > 42 else name
        self._name_lbl = QLabel(display)
        layout.addWidget(self._name_lbl, stretch=1)

        # 파일 크기 or 폴더 표시
        if self._is_dir:
            meta_text = "폴더 ▶"
        else:
            try:
                sz = self._path.stat().st_size
                meta_text = _fmt_bytes(sz)
            except OSError:
                meta_text = ""

        meta = QLabel(meta_text)
        meta.setStyleSheet("font-size: 11px; color: #5F6B79; background: transparent;")
        layout.addWidget(meta)

        # 선택 체크박스 (지원 파일만)
        if self._supported:
            self._check = QLabel("☐")
            self._check.setFixedWidth(20)
            self._check.setAlignment(Qt.AlignCenter)
            self._check.setStyleSheet("font-size: 16px; color: #2F5D8A; background: transparent;")
            layout.addWidget(self._check)
            self._update_check()
        else:
            self._check = None

        # 미지원 파일 dim
        if not self._is_dir and not self._supported:
            self._name_lbl.setStyleSheet("color: #5F6B79; background: transparent;")

    def _update_check(self):
        if self._check:
            self._check.setText("☑" if self._selected else "☐")

    def _update_style(self):
        if self._selected:
            bg = "#E1E7EE"
            bd = "#2F5D8A"
        elif self._is_dir:
            bg = "#F5F7F9"
            bd = "#CED6DF"
        else:
            bg = "#FFFFFF"
            bd = "#CED6DF"
        self.setStyleSheet(
            f"FileRow {{ background: {bg}; border-radius: 8px; border: 1px solid {bd}; }}"
            "FileRow:hover { background: #DCE2E8; }"
        )

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self._is_dir:
            self.folder_clicked.emit(str(self._path))
        elif self._supported:
            self._selected = not self._selected
            self._update_check()
            self._update_style()
            self.file_toggled.emit(str(self._path), self._selected)


# ══════════════════════════════════════════════════════════════════
#  파일 복사 워커 (USB → UPLOADS_DIR)
# ══════════════════════════════════════════════════════════════════

class FileCopyWorker(QThread):
    """USB 파일을 save_document 로 UPLOADS_DIR 에 복사·등록"""
    copied   = Signal(int)   # doc_id
    error    = Signal(str)

    def __init__(self, src: Path):
        super().__init__()
        self._src = src

    def run(self):
        try:
            doc = save_document(str(self._src), move=False)
            self.copied.emit(doc.id)
        except Exception as e:
            self.error.emit(str(e))


# ══════════════════════════════════════════════════════════════════
#  메인 드라이브 위젯
# ══════════════════════════════════════════════════════════════════

class FileExportWorker(QThread):
    """앱 문서(UPLOADS_DIR)를 드라이브로 복사"""
    done  = Signal(str)   # dst path
    error = Signal(str)

    def __init__(self, src: Path, dst_dir: Path, name: str):
        super().__init__()
        self._src = src
        self._dst_dir = dst_dir
        self._name = name

    def run(self):
        try:
            dst = self._dst_dir / self._name
            if dst.exists():
                stem, suffix = dst.stem, dst.suffix
                i = 1
                while dst.exists():
                    dst = self._dst_dir / f"{stem}_{i}{suffix}"
                    i += 1
            shutil.copy2(str(self._src), str(dst))
            self.done.emit(str(dst))
        except Exception as e:
            self.error.emit(str(e))


class DriveWidget(QWidget):
    """USB/외장 드라이브 탐색 + 가져오기 / 내보내기"""

    files_imported  = Signal()
    status_updated  = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_drive: Optional[str]   = None
        self._current_folder: Optional[Path] = None
        self._history: list[Path]            = []
        self._selected: set[str]             = set()
        self._drive_cards: list[DriveCard]   = []
        self._copy_worker:    Optional[FileCopyWorker]         = None
        self._process_worker: Optional[DocumentProcessWorker]  = None
        self._export_worker:  Optional[FileExportWorker]       = None
        self._exp_names: dict = {}   # stored_path → 원래 파일명
        self._import_queue: deque[Path] = deque()
        self._export_queue: deque[Path] = deque()
        self._setup_ui()
        self._setup_watcher()
        self._refresh_drives()

    # ── UI 구성 ───────────────────────────────────────────────────

    def _setup_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setStyleSheet("QSplitter::handle { background: #DCE2E8; }")

        # ── 왼쪽: 드라이브 목록 ────────────────────────────────
        left = QWidget()
        left.setMinimumWidth(220)
        left.setMaximumWidth(280)
        left.setStyleSheet("background: #F5F7F9; border-right: 1px solid #DCE2E8;")
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(0)

        # 헤더
        lh = QWidget()
        lh.setFixedHeight(52)
        lh.setStyleSheet("background: #F5F7F9; border-bottom: 1px solid #DCE2E8;")
        lhl = QHBoxLayout(lh)
        lhl.setContentsMargins(16, 0, 12, 0)
        drive_title = QLabel("드라이브")
        drive_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #556170; background: transparent;")
        lhl.addWidget(drive_title, stretch=1)
        self._refresh_btn = QPushButton("↻")
        self._refresh_btn.setFixedSize(28, 28)
        self._refresh_btn.setToolTip("드라이브 목록 새로고침")
        self._refresh_btn.setCursor(Qt.PointingHandCursor)
        self._refresh_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 6px; font-size: 14px; }"
            "QPushButton:hover { color: #2F5D8A; border-color: #2F5D8A; }"
        )
        self._refresh_btn.clicked.connect(self._refresh_drives)
        lhl.addWidget(self._refresh_btn)
        lv.addWidget(lh)

        # 드라이브 스크롤 영역
        drive_scroll = QScrollArea()
        drive_scroll.setWidgetResizable(True)
        drive_scroll.setFrameShape(QFrame.NoFrame)
        drive_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._drive_container = QWidget()
        self._drive_container.setStyleSheet("background: transparent;")
        self._drive_layout = QVBoxLayout(self._drive_container)
        self._drive_layout.setContentsMargins(10, 10, 10, 10)
        self._drive_layout.setSpacing(6)
        self._drive_layout.addStretch()
        drive_scroll.setWidget(self._drive_container)
        lv.addWidget(drive_scroll, stretch=1)

        splitter.addWidget(left)

        # ── 오른쪽: 탭 (가져오기 / 내보내기) ─────────────────
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)

        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.setStyleSheet(
            "QTabBar::tab { padding: 8px 20px; font-size: 13px; }"
        )
        rv.addWidget(self._tabs)

        # ── 탭 1: 가져오기 ───────────────────────────────────
        import_tab = QWidget()
        itv = QVBoxLayout(import_tab)
        itv.setContentsMargins(0, 0, 0, 0)
        itv.setSpacing(0)

        # 헤더 (빵 부스러기 + 뒤로가기)
        rh = QWidget()
        rh.setFixedHeight(52)
        rh.setStyleSheet("background: #F5F7F9; border-bottom: 1px solid #DCE2E8;")
        rhl = QHBoxLayout(rh)
        rhl.setContentsMargins(18, 0, 18, 0)
        rhl.setSpacing(10)

        self._back_btn = QPushButton("← 뒤로")
        self._back_btn.setFixedHeight(30)
        self._back_btn.setCursor(Qt.PointingHandCursor)
        self._back_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 6px; padding: 0 12px; font-size: 12px; }"
            "QPushButton:hover { color: #1C2633; border-color: #2F5D8A; }"
            "QPushButton:disabled { color: #8D98A5; border-color: #DCE2E8; }"
        )
        self._back_btn.clicked.connect(self._go_back)
        rhl.addWidget(self._back_btn)

        self._breadcrumb = QLabel("드라이브를 선택하세요")
        self._breadcrumb.setStyleSheet("color: #556170; font-size: 12px; background: transparent;")
        self._breadcrumb.setWordWrap(False)
        rhl.addWidget(self._breadcrumb, stretch=1)

        self._sel_lbl = QLabel("")
        self._sel_lbl.setStyleSheet("color: #2F5D8A; font-size: 11px; font-weight: bold; background: transparent;")
        rhl.addWidget(self._sel_lbl)
        itv.addWidget(rh)

        # 파일 스크롤 영역
        file_scroll = QScrollArea()
        file_scroll.setWidgetResizable(True)
        file_scroll.setFrameShape(QFrame.NoFrame)
        file_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._file_container = QWidget()
        self._file_container.setStyleSheet("background: transparent;")
        self._file_layout = QVBoxLayout(self._file_container)
        self._file_layout.setContentsMargins(18, 12, 18, 12)
        self._file_layout.setSpacing(5)
        self._file_layout.addStretch()
        file_scroll.setWidget(self._file_container)
        itv.addWidget(file_scroll, stretch=1)

        # 가져오기 액션바
        action_bar = QWidget()
        action_bar.setFixedHeight(62)
        action_bar.setStyleSheet("background: #F5F7F9; border-top: 1px solid #DCE2E8;")
        abl = QHBoxLayout(action_bar)
        abl.setContentsMargins(18, 0, 18, 0)
        abl.setSpacing(12)

        self._select_all_btn = QPushButton("전체 선택")
        self._select_all_btn.setFixedHeight(34)
        self._select_all_btn.setCursor(Qt.PointingHandCursor)
        self._select_all_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 8px; padding: 0 14px; font-size: 12px; }"
            "QPushButton:hover { color: #1C2633; }"
        )
        self._select_all_btn.clicked.connect(self._select_all)

        self._clear_btn = QPushButton("선택 해제")
        self._clear_btn.setFixedHeight(34)
        self._clear_btn.setCursor(Qt.PointingHandCursor)
        self._clear_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 8px; padding: 0 14px; font-size: 12px; }"
            "QPushButton:hover { color: #1C2633; }"
        )
        self._clear_btn.clicked.connect(self._clear_selection)

        abl.addWidget(self._select_all_btn)
        abl.addWidget(self._clear_btn)
        abl.addStretch()

        self._import_status = QLabel("")
        self._import_status.setStyleSheet("color: #2C5E46; font-size: 11px; background: transparent;")
        abl.addWidget(self._import_status)

        self._import_btn = QPushButton("⬇  앱으로 가져오기")
        self._import_btn.setFixedHeight(38)
        self._import_btn.setMinimumWidth(160)
        self._import_btn.setCursor(Qt.PointingHandCursor)
        self._import_btn.setEnabled(False)
        self._import_btn.setStyleSheet(
            "QPushButton { background: #2F5D8A; color: #fff; border-radius: 8px;"
            "padding: 0 18px; font-size: 13px; font-weight: bold; }"
            "QPushButton:hover { background: #244A6E; }"
            "QPushButton:disabled { background: #CED6DF; color: #5F6B79; }"
        )
        self._import_btn.clicked.connect(self._import_selected)
        abl.addWidget(self._import_btn)
        itv.addWidget(action_bar)

        self._tabs.addTab(import_tab, "  ⬇  가져오기  ")

        # ── 탭 2: 내보내기 ───────────────────────────────────
        export_tab = QWidget()
        etv = QVBoxLayout(export_tab)
        etv.setContentsMargins(0, 0, 0, 0)
        etv.setSpacing(0)

        # 내보내기 헤더
        eh = QWidget()
        eh.setFixedHeight(52)
        eh.setStyleSheet("background: #F5F7F9; border-bottom: 1px solid #DCE2E8;")
        ehl = QHBoxLayout(eh)
        ehl.setContentsMargins(18, 0, 18, 0)
        ehl.setSpacing(10)
        exp_title = QLabel("앱에 등록된 문서를 드라이브로 복사합니다")
        exp_title.setStyleSheet("color: #556170; font-size: 12px; background: transparent;")
        ehl.addWidget(exp_title, stretch=1)
        self._exp_sel_lbl = QLabel("")
        self._exp_sel_lbl.setStyleSheet("color: #2F5D8A; font-size: 11px; font-weight: bold; background: transparent;")
        ehl.addWidget(self._exp_sel_lbl)
        etv.addWidget(eh)

        # 앱 문서 목록
        exp_scroll = QScrollArea()
        exp_scroll.setWidgetResizable(True)
        exp_scroll.setFrameShape(QFrame.NoFrame)
        exp_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._exp_container = QWidget()
        self._exp_container.setStyleSheet("background: transparent;")
        self._exp_layout = QVBoxLayout(self._exp_container)
        self._exp_layout.setContentsMargins(18, 12, 18, 12)
        self._exp_layout.setSpacing(5)
        self._exp_layout.addStretch()
        exp_scroll.setWidget(self._exp_container)
        etv.addWidget(exp_scroll, stretch=1)

        # 내보내기 액션바
        exp_bar = QWidget()
        exp_bar.setFixedHeight(62)
        exp_bar.setStyleSheet("background: #F5F7F9; border-top: 1px solid #DCE2E8;")
        ebl = QHBoxLayout(exp_bar)
        ebl.setContentsMargins(18, 0, 18, 0)
        ebl.setSpacing(12)

        self._exp_select_all_btn = QPushButton("전체 선택")
        self._exp_select_all_btn.setFixedHeight(34)
        self._exp_select_all_btn.setCursor(Qt.PointingHandCursor)
        self._exp_select_all_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 8px; padding: 0 14px; font-size: 12px; }"
            "QPushButton:hover { color: #1C2633; }"
        )
        self._exp_select_all_btn.clicked.connect(self._exp_select_all)

        self._exp_clear_btn = QPushButton("선택 해제")
        self._exp_clear_btn.setFixedHeight(34)
        self._exp_clear_btn.setCursor(Qt.PointingHandCursor)
        self._exp_clear_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #556170; border: 1px solid #CED6DF;"
            "border-radius: 8px; padding: 0 14px; font-size: 12px; }"
            "QPushButton:hover { color: #1C2633; }"
        )
        self._exp_clear_btn.clicked.connect(self._exp_clear_selection)

        ebl.addWidget(self._exp_select_all_btn)
        ebl.addWidget(self._exp_clear_btn)
        ebl.addStretch()

        self._export_status = QLabel("")
        self._export_status.setStyleSheet("color: #2C5E46; font-size: 11px; background: transparent;")
        ebl.addWidget(self._export_status)

        self._export_btn = QPushButton("⬆  드라이브로 내보내기")
        self._export_btn.setFixedHeight(38)
        self._export_btn.setMinimumWidth(180)
        self._export_btn.setCursor(Qt.PointingHandCursor)
        self._export_btn.setEnabled(False)
        self._export_btn.setStyleSheet(
            "QPushButton { background: #3B7D5E; color: #fff; border-radius: 8px;"
            "padding: 0 18px; font-size: 13px; font-weight: bold; }"
            "QPushButton:hover { background: #2C5E46; }"
            "QPushButton:disabled { background: #CED6DF; color: #5F6B79; }"
        )
        self._export_btn.clicked.connect(self._export_selected)
        ebl.addWidget(self._export_btn)
        etv.addWidget(exp_bar)

        self._tabs.addTab(export_tab, "  ⬆  내보내기  ")
        self._tabs.currentChanged.connect(self._on_tab_changed)

        splitter.addWidget(right)
        splitter.setSizes([240, 700])
        root.addWidget(splitter)

        self._exp_selected: set[str] = set()

        # 플레이스홀더
        self._placeholder = QLabel()
        self._placeholder.setAlignment(Qt.AlignCenter)
        self._placeholder.setStyleSheet(
            "color: #5F6B79; font-size: 14px; background: transparent; padding: 40px;"
        )

    # ── 드라이브 감지 ─────────────────────────────────────────────

    def _setup_watcher(self):
        self._watcher = QFileSystemWatcher(self)
        self._watcher.addPath("/Volumes")
        self._watcher.directoryChanged.connect(self._on_volumes_changed)

        # 폴링 폴백 (QFileSystemWatcher가 /Volumes 변경을 못 잡는 경우 대비)
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._check_drive_changes)
        self._poll_timer.start(2500)
        self._last_drive_paths: set[str] = set()

    def _on_volumes_changed(self, _: str):
        QTimer.singleShot(800, self._refresh_drives)  # 마운트 완료 대기

    def _check_drive_changes(self):
        current = {v.rootPath() for v in _get_external_volumes()}
        if current != self._last_drive_paths:
            self._last_drive_paths = current
            self._refresh_drives()

    def _refresh_drives(self):
        """드라이브 목록 갱신"""
        vols = _get_external_volumes()
        self._last_drive_paths = {v.rootPath() for v in vols}

        # 기존 카드 제거
        while self._drive_layout.count() > 1:
            item = self._drive_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._drive_cards.clear()

        if not vols:
            empty = QLabel("연결된 드라이브 없음\n\nUSB를 연결하면\n자동으로 표시됩니다")
            empty.setAlignment(Qt.AlignCenter)
            empty.setWordWrap(True)
            empty.setStyleSheet(
                "color: #5F6B79; font-size: 12px; background: transparent; padding: 20px 10px;"
            )
            self._drive_layout.insertWidget(0, empty)
            self._show_no_drive()
            return

        for i, vol in enumerate(vols):
            active = (vol.rootPath() == self._active_drive)
            card = DriveCard(vol, active)
            card.clicked.connect(self._on_drive_selected)
            self._drive_cards.append(card)
            self._drive_layout.insertWidget(i, card)

        # 현재 선택한 드라이브가 사라졌으면 초기화
        paths = {v.rootPath() for v in vols}
        if self._active_drive and self._active_drive not in paths:
            self._active_drive = None
            self._current_folder = None
            self._history.clear()
            self._show_no_drive()

    # ── 드라이브 선택 ─────────────────────────────────────────────

    def _on_drive_selected(self, path: str):
        self._active_drive = path
        self._history.clear()
        self._selected.clear()
        for card in self._drive_cards:
            card.set_active(card._path == path)
        self._browse(Path(path))

    def _show_no_drive(self):
        self._clear_file_list()
        self._breadcrumb.setText("드라이브를 선택하세요")
        self._back_btn.setEnabled(False)
        self._update_sel_label()

    # ── 파일 탐색 ─────────────────────────────────────────────────

    def _browse(self, folder: Path):
        """폴더 내용 표시"""
        self._current_folder = folder
        self._clear_file_list()

        try:
            entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            self._set_placeholder("접근 권한이 없습니다")
            return
        except Exception as e:
            self._set_placeholder(f"오류: {e}")
            return

        # 숨김 파일 제외
        entries = [e for e in entries if not e.name.startswith(".")]

        if not entries:
            self._set_placeholder("폴더가 비어 있습니다")
        else:
            self._file_layout.removeItem(
                self._file_layout.itemAt(self._file_layout.count() - 1)
            )
            for entry in entries:
                selected = str(entry) in self._selected
                row = FileRow(entry, selected)
                row.folder_clicked.connect(self._enter_folder)
                row.file_toggled.connect(self._on_file_toggled)
                self._file_layout.addWidget(row)
            self._file_layout.addStretch()

        # 빵 부스러기 갱신
        try:
            rel = folder.relative_to(Path(self._active_drive))
            parts = ["💾 " + (Path(self._active_drive).name or "드라이브")] + list(rel.parts)
            self._breadcrumb.setText("  /  ".join(parts))
        except ValueError:
            self._breadcrumb.setText(str(folder))

        self._back_btn.setEnabled(bool(self._history))
        self._update_sel_label()

    def _enter_folder(self, path: str):
        if self._current_folder:
            self._history.append(self._current_folder)
        self._browse(Path(path))

    def _go_back(self):
        if self._history:
            prev = self._history.pop()
            self._browse(prev)

    def _clear_file_list(self):
        while self._file_layout.count():
            item = self._file_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._file_layout.addStretch()

    def _set_placeholder(self, text: str):
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("color: #5F6B79; font-size: 13px; background: transparent; padding: 40px;")
        self._file_layout.insertWidget(0, lbl)

    # ── 선택 ──────────────────────────────────────────────────────

    def _on_file_toggled(self, path: str, selected: bool):
        if selected:
            self._selected.add(path)
        else:
            self._selected.discard(path)
        self._update_sel_label()

    def _select_all(self):
        """현재 폴더의 지원 파일 전체 선택"""
        if not self._current_folder:
            return
        for i in range(self._file_layout.count()):
            item = self._file_layout.itemAt(i)
            if not item or not item.widget():
                continue
            row = item.widget()
            if isinstance(row, FileRow) and row._supported and not row._selected:
                row._selected = True
                row._update_check()
                row._update_style()
                self._selected.add(str(row._path))
        self._update_sel_label()

    def _clear_selection(self):
        for i in range(self._file_layout.count()):
            item = self._file_layout.itemAt(i)
            if not item or not item.widget():
                continue
            row = item.widget()
            if isinstance(row, FileRow) and row._selected:
                row._selected = False
                row._update_check()
                row._update_style()
        self._selected.clear()
        self._update_sel_label()

    def _update_sel_label(self):
        n = len(self._selected)
        self._sel_lbl.setText(f"{n}개 선택됨" if n else "")
        self._import_btn.setEnabled(n > 0)

    # ── 가져오기 ──────────────────────────────────────────────────

    def _import_selected(self):
        if not self._selected:
            return

        # 크기 사전 검사
        oversized = []
        valid: list[Path] = []
        for p_str in list(self._selected):
            p = Path(p_str)
            try:
                mb = p.stat().st_size / (1024 * 1024)
                if mb > MAX_FILE_SIZE_MB:
                    oversized.append(f"{p.name} ({mb:.1f}MB)")
                else:
                    valid.append(p)
            except OSError:
                valid.append(p)

        if oversized:
            QMessageBox.warning(
                self, "파일 크기 초과",
                f"최대 {MAX_FILE_SIZE_MB}MB를 초과한 파일은 제외됩니다:\n"
                + "\n".join(oversized),
            )

        if not valid:
            return

        self._import_queue.extend(valid)
        self._clear_selection()
        self._import_btn.setEnabled(False)
        self._process_next_import()

    def _process_next_import(self):
        if not self._import_queue:
            self._import_status.setText("")
            self.files_imported.emit()
            self.status_updated.emit("가져오기 완료 ✓")
            return

        src = self._import_queue[0]
        n_left = len(self._import_queue)
        self._import_status.setText(f"복사 중… ({n_left}개 남음)")
        self.status_updated.emit(f"USB 가져오기: {src.name}")

        self._copy_worker = FileCopyWorker(src)
        self._copy_worker.copied.connect(self._on_copy_done)
        self._copy_worker.error.connect(self._on_copy_error)
        self._copy_worker.start()

    def _on_copy_done(self, doc_id: int):
        if self._import_queue:
            self._import_queue.popleft()

        n_left = len(self._import_queue)
        self._import_status.setText(f"파이프라인 처리 중…  ({n_left}개 남음)")

        # 파이프라인 (추출→청킹→임베딩→인덱싱)
        self._process_worker = DocumentProcessWorker(doc_id)
        self._process_worker.progress.connect(self.status_updated)
        self._process_worker.finished.connect(self._on_pipeline_done)
        self._process_worker.error_occurred.connect(self._on_pipeline_error)
        self._process_worker.start()

    def _on_pipeline_done(self, _doc_id: int):
        self._process_next_import()

    def _on_copy_error(self, msg: str):
        if self._import_queue:
            failed = self._import_queue.popleft()
            QMessageBox.warning(self, "가져오기 실패", f"{failed.name}\n\n{msg}")
        self._process_next_import()

    def _on_pipeline_error(self, msg: str):
        # _on_copy_done 에서 이미 대기열을 비웠다 — 여기서 또 빼면 다음 파일이 건너뛰어진다
        QMessageBox.warning(self, "문서 처리 실패", msg)
        self._process_next_import()

    # ── 탭 전환 ──────────────────────────────────────────────────────

    def _on_tab_changed(self, idx: int):
        if idx == 1:
            self._refresh_export_list()

    # ── 내보내기 ──────────────────────────────────────────────────────

    def _refresh_export_list(self):
        """UPLOADS_DIR 내 파일 목록을 내보내기 탭에 표시"""
        while self._exp_layout.count():
            item = self._exp_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._exp_layout.addStretch()

        # 업로드 파일은 UUID 이름으로 저장된다 — DB 의 원래 파일명으로 보여주고 내보낸다
        docs = [d for d in get_all_documents() if Path(d.stored_path).is_file()]
        self._exp_names = {d.stored_path: d.filename for d in docs}
        files = sorted((Path(d.stored_path) for d in docs),
                       key=lambda p: self._exp_names[str(p)].lower())

        if not files:
            lbl = QLabel("등록된 문서가 없습니다")
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("color: #5F6B79; font-size: 13px; background: transparent; padding: 40px;")
            self._exp_layout.insertWidget(0, lbl)
            return

        self._exp_layout.removeItem(self._exp_layout.itemAt(self._exp_layout.count() - 1))
        for f in files:
            row = self._make_exp_row(f)
            self._exp_layout.addWidget(row)
        self._exp_layout.addStretch()
        self._update_exp_sel_label()

    def _make_exp_row(self, path: Path) -> QWidget:
        selected = str(path) in self._exp_selected
        row = QWidget()
        row.setFixedHeight(48)
        row.setCursor(Qt.PointingHandCursor)
        row._path = path
        row._selected = selected

        layout = QHBoxLayout(row)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(10)

        icon = QLabel("📄" if path.suffix.lower() == ".pdf" else "📝")
        icon.setStyleSheet("font-size: 16px; background: transparent;")
        layout.addWidget(icon)

        name = self._exp_names.get(str(path), path.name)
        display = (name[:48] + "…") if len(name) > 48 else name
        name_lbl = QLabel(display)
        name_lbl.setStyleSheet("color: #1C2633; font-size: 13px; background: transparent;")
        layout.addWidget(name_lbl, stretch=1)

        try:
            sz = path.stat().st_size
            meta_text = _fmt_bytes(sz)
        except OSError:
            meta_text = ""
        meta = QLabel(meta_text)
        meta.setStyleSheet("font-size: 11px; color: #5F6B79; background: transparent;")
        layout.addWidget(meta)

        check = QLabel("☑" if selected else "☐")
        check.setFixedWidth(20)
        check.setAlignment(Qt.AlignCenter)
        check.setStyleSheet("font-size: 16px; color: #2F5D8A; background: transparent;")
        layout.addWidget(check)
        row._check = check

        def _toggle(event, r=row):
            r._selected = not r._selected
            r._check.setText("☑" if r._selected else "☐")
            if r._selected:
                self._exp_selected.add(str(r._path))
                r.setStyleSheet("QWidget { background: #E1E7EE; border-radius: 8px; border: 1px solid #2F5D8A; }")
            else:
                self._exp_selected.discard(str(r._path))
                r.setStyleSheet("QWidget { background: #FFFFFF; border-radius: 8px; border: 1px solid #CED6DF; }")
            self._update_exp_sel_label()

        row.mousePressEvent = _toggle
        bg = "#E1E7EE" if selected else "#FFFFFF"
        bd = "#2F5D8A" if selected else "#CED6DF"
        row.setStyleSheet(f"QWidget {{ background: {bg}; border-radius: 8px; border: 1px solid {bd}; }}")
        return row

    def _exp_select_all(self):
        for i in range(self._exp_layout.count()):
            item = self._exp_layout.itemAt(i)
            if not item or not item.widget():
                continue
            row = item.widget()
            if hasattr(row, "_path") and not row._selected:
                row._selected = True
                row._check.setText("☑")
                self._exp_selected.add(str(row._path))
                row.setStyleSheet("QWidget { background: #E1E7EE; border-radius: 8px; border: 1px solid #2F5D8A; }")
        self._update_exp_sel_label()

    def _exp_clear_selection(self):
        for i in range(self._exp_layout.count()):
            item = self._exp_layout.itemAt(i)
            if not item or not item.widget():
                continue
            row = item.widget()
            if hasattr(row, "_path") and row._selected:
                row._selected = False
                row._check.setText("☐")
                row.setStyleSheet("QWidget { background: #FFFFFF; border-radius: 8px; border: 1px solid #CED6DF; }")
        self._exp_selected.clear()
        self._update_exp_sel_label()

    def _update_exp_sel_label(self):
        n = len(self._exp_selected)
        self._exp_sel_lbl.setText(f"{n}개 선택됨" if n else "")
        can_export = n > 0 and bool(self._active_drive)
        self._export_btn.setEnabled(can_export)
        if n > 0 and not self._active_drive:
            self._export_status.setText("← 드라이브를 먼저 선택하세요")
        else:
            self._export_status.setText("")

    def _export_selected(self):
        if not self._exp_selected or not self._active_drive:
            return

        # 내보낼 대상 폴더 선택
        dst_dir = QFileDialog.getExistingDirectory(
            self, "내보낼 폴더 선택", self._active_drive
        )
        if not dst_dir:
            return

        dst_path = Path(dst_dir)
        self._export_queue.extend(Path(p) for p in list(self._exp_selected))
        self._exp_clear_selection()
        self._export_btn.setEnabled(False)
        self._process_next_export(dst_path)

    def _process_next_export(self, dst_path: Path):
        if not self._export_queue:
            self._export_status.setText("")
            self.status_updated.emit("내보내기 완료 ✓")
            return

        src = self._export_queue[0]
        name = self._exp_names.get(str(src), src.name)
        n_left = len(self._export_queue)
        self._export_status.setText(f"복사 중… ({n_left}개 남음)")
        self.status_updated.emit(f"내보내기: {name}")

        self._export_worker = FileExportWorker(src, dst_path, name)
        self._export_worker.done.connect(lambda _p, d=dst_path: self._on_export_done(d))
        self._export_worker.error.connect(self._on_export_error)
        self._export_worker.start()

    def _on_export_done(self, dst_path: Path):
        if self._export_queue:
            self._export_queue.popleft()
        self._process_next_export(dst_path)

    def _on_export_error(self, msg: str):
        if self._export_queue:
            failed = self._export_queue.popleft()
            QMessageBox.warning(self, "내보내기 실패",
                                f"{self._exp_names.get(str(failed), failed.name)}\n\n{msg}")
        # dst_path 복구 불가 — 큐 비움
        self._export_queue.clear()
        self._export_status.setText("")
