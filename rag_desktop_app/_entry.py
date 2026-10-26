"""SecondMind — PyInstaller 진입점.

이 파일은 pyinstaller가 분석하는 단 하나의 스크립트다.
직접 실행하지 말 것 — 개발 환경 진입점은 `python -m gui.main`.
"""
from __future__ import annotations

import multiprocessing
import os
import sys
from pathlib import Path

# 반드시 맨 먼저: 모델 로딩(tqdm 잠금 등)이 multiprocessing 자식 프로세스(resource_tracker)를 띄우면
# 번들에서는 sys.executable = 이 앱이라 자식이 앱 전체를 다시 실행한다 → 창이 끝없이 다시 뜬다.
# freeze_support() 가 자식 실행을 가로채 원래 할 일만 하고 끝나게 한다.
multiprocessing.freeze_support()


# ── frozen 앱 전용 초기화 ─────────────────────────────────────────────────
def _bootstrap_frozen() -> None:
    """PyInstaller 번들 실행 시에만 호출되는 사전 초기화."""
    if not getattr(sys, "frozen", False):
        return

    # 번들 내 루트를 sys.path 최우선 등록 (모든 import 통일)
    meipass = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    for p in [str(meipass)]:
        if p not in sys.path:
            sys.path.insert(0, p)

    # macOS Qt 안정화 (main.py와 동일, 이중 설정 무방)
    os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")
    os.environ.setdefault("QT_MAC_WANTS_LAYER", "1")
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false;qt.text.*=false")

    # 콘솔 없는 앱에서 오류를 파일에 기록
    _redirect_stderr_to_log()


def _redirect_stderr_to_log() -> None:
    """crash 추적을 위해 stderr를 ~/Library/…/SecondMind/logs/ 에 기록."""
    import datetime
    try:
        log_dir = (
            Path.home() / "Library" / "Application Support" / "SecondMind" / "logs"
        )
        log_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        log_path = log_dir / f"secondmind_{ts}.log"
        # 오래된 로그 정리 (최근 10개만 유지)
        logs = sorted(log_dir.glob("secondmind_*.log"))
        for old in logs[:-9]:
            try:
                old.unlink()
            except OSError:
                pass
        fh = open(log_path, "w", encoding="utf-8", buffering=1)
        sys.stderr = fh
        # 강제 종료·크래시(SIGSEGV/SIGABRT 등) 때 모든 스레드의 파이썬 스택을 로그에 남긴다
        import faulthandler
        faulthandler.enable(fh, all_threads=True)
    except Exception:
        pass  # 로그 실패해도 앱은 구동


# ── 메인 ────────────────────────────────────────────────────────────────────
_bootstrap_frozen()

from gui.main import main  # noqa: E402 — bootstrap 후 import
sys.exit(main())
