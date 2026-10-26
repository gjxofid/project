"""PLAN_12 — W3: SecondMind v1 진입점.

사용:
    cd ~/Desktop/2026_2/rag_desktop_app
    python -m gui.main

이 파일은 *유일한* 사용자 진입점이다 (CLAUDE.md 2026_2 §2 rule 2).
이전 폴더 `main.py` 의 macOS 안정화·테마(STYLESHEET)·폰트 적용을 그대로 흡수했다.
"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path


# ── macOS Qt 초기화 안정화 (이전 폴더 main.py 와 동일) ─────────────────
os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")
os.environ.setdefault("QT_MAC_WANTS_LAYER", "1")
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false;qt.text.*=false")


def _ensure_root_on_path() -> None:
    """rag_desktop_app/ 를 sys.path 에 추가 (직접 실행 시 안전망)."""
    here = Path(__file__).resolve().parent          # gui/
    root = here.parent                              # rag_desktop_app/
    s = str(root)
    if s not in sys.path:
        sys.path.insert(0, s)


def _warm_up_models() -> None:
    """창이 뜬 뒤 백그라운드에서 임베더·LLM 을 미리 올려 첫 질문을 기다리지 않게 한다.

    ML 패키지가 없거나 로드에 실패해도 앱은 그대로 — 첫 질문 때 다시 시도된다.
    """
    import threading

    def run():
        try:
            from services.embedding_service import embed_query
            embed_query("준비")
            from core.local_llm import warm_up
            warm_up()
        except Exception as exc:
            print(f"[안내] 모델 미리 불러오기 건너뜀: {exc}", file=sys.stderr)

    threading.Thread(target=run, name="model-warmup", daemon=True).start()


def _init_db_best_effort() -> None:
    """DB 가 준비 안 됐어도 앱은 떠야 한다 — 실패는 stderr 로만."""
    try:
        from database import init_db
        init_db()
    except Exception as exc:
        print(f"[경고] DB 초기화 실패 — 계속 진행합니다: {exc}", file=sys.stderr)


def _pick_font():
    """macOS/Linux 환경에 따라 안전한 폰트 선택."""
    from PySide6.QtGui import QFont, QFontDatabase
    available = set(QFontDatabase.families())
    for name in ("Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", "Arial"):
        if name in available:
            return QFont(name, 13)
    return QFont()


def _center_window(window) -> None:
    """주 화면 기준으로 창을 중앙에 배치."""
    from PySide6.QtWidgets import QApplication
    screen = QApplication.primaryScreen()
    if screen is None:
        return
    geo = screen.availableGeometry()
    fw = window.frameGeometry()
    window.move(
        geo.left() + (geo.width()  - fw.width())  // 2,
        geo.top()  + (geo.height() - fw.height()) // 2,
    )


def main(argv=None) -> int:
    _ensure_root_on_path()
    _init_db_best_effort()

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        print(f"PySide6 가 설치돼 있지 않습니다: {exc}", file=sys.stderr)
        print("설치:  pip install PySide6", file=sys.stderr)
        return 2

    from gui.main_window import MainWindow

    # STYLESHEET 는 선택사항 (style.py 없거나 import 실패해도 GUI 는 뜬다)
    stylesheet = None
    try:
        from gui.style import STYLESHEET
        stylesheet = STYLESHEET
    except Exception as exc:
        print(f"[경고] 테마 로드 실패 — 기본 스타일로 진행: {exc}", file=sys.stderr)

    app = QApplication.instance() or QApplication(argv or sys.argv)
    app.setApplicationName("SecondMind")
    app.setApplicationVersion("1.0.0")
    if stylesheet:
        app.setStyleSheet(stylesheet)
    app.setFont(_pick_font())

    try:
        win = MainWindow()
        _center_window(win)
        win.show()
        win.raise_()
        win.activateWindow()
        app.processEvents()
        _warm_up_models()
    except Exception:
        print("[오류] 메인 윈도우 생성 실패:", file=sys.stderr)
        traceback.print_exc()
        return 1

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
