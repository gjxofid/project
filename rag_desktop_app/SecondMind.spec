# -*- mode: python ; coding: utf-8 -*-
# ══════════════════════════════════════════════════════════════════
#  SecondMind — PyInstaller 패키징 설정
#
#  빌드 방법:
#    build_app.command 더블클릭  (자동 설치·빌드·복사)
#  또는 수동:
#    pip install pyinstaller
#    cd ~/Desktop/2026_2/rag_desktop_app
#    pyinstaller SecondMind.spec --clean --noconfirm
#
#  출력: ~/.cache/secondmind-build/dist/SecondMind.app  (macOS 독립 실행 번들)
#
#  데이터 저장 위치 (런타임):
#    ~/Library/Application Support/SecondMind/
#      ├── uploads/        ← 업로드 문서
#      ├── indexes/        ← FAISS 인덱스
#      ├── models/         ← 모델 캐시
#      ├── hf_cache/       ← HuggingFace 모델 다운로드 캐시
#      ├── logs/           ← 오류 로그 (crash 추적)
#      └── rag_system.db   ← SQLite DB
# ══════════════════════════════════════════════════════════════════

from pathlib import Path

PROJECT_ROOT = Path(SPECPATH)  # SecondMind.spec 이 있는 디렉토리


# ── 번들에 포함할 데이터 파일 ────────────────────────────────────────────────
datas = [
    # eval 골든셋 (런타임 평가에 사용)
    (str(PROJECT_ROOT / "eval" / "golden_v0.yaml"), "eval"),
    # GUI 리소스 (style.py 등)
    (str(PROJECT_ROOT / "gui"), "gui"),
    # core / services / eval Python 소스 (hiddenimport 보조)
    (str(PROJECT_ROOT / "core"), "core"),
    (str(PROJECT_ROOT / "services"), "services"),
    (str(PROJECT_ROOT / "eval"), "eval"),
]


# ── 숨겨진 임포트 (PyInstaller 자동 탐지 누락분) ───────────────────────────
hiddenimports = [
    # ── 앱 내부 ──
    "config",
    "database",
    "models",
    "schemas",
    "core.chunker",
    "core.file_creator",
    "core.mail_composer",
    "core.disambiguator",
    "core.local_embedder",
    "core.local_llm",
    "core.preprocessor",
    "core.text_extractor",
    "services.category_service",
    "services.contact_service",
    "services.mail_service",
    "services.followup_service",
    "services.disambiguation_service",
    "services.document_processor",
    "services.document_service",
    "services.embedding_service",
    "services.index_service",
    "services.rag_service",
    "services.search_service",
    "services.summary_service",
    "gui.animated_progress",
    "gui.candidate_dialog",
    "gui.category_widget",
    "gui.contact_widget",
    "gui.dashboard_widget",
    "gui.document_list_widget",
    "gui.drive_widget",
    "gui.file_creator_widget",
    "gui.followup_card",
    "gui.hover_fx",
    "gui.icons",
    "gui.mail_compose_dialog",
    "gui.file_selector",
    "gui.main_window",
    "gui.qa_widget",
    "gui.search_widget",
    "gui.settings_widget",
    "gui.style",
    "gui.summary_widget",
    "gui.upload_widget",
    "gui.workers",
    # ── SQLAlchemy ──
    "sqlalchemy",
    "sqlalchemy.dialects.sqlite",
    "sqlalchemy.dialects.sqlite.pysqlite",
    "sqlalchemy.orm",
    "sqlalchemy.event",
    "sqlalchemy.pool",
    "sqlalchemy.engine",
    "sqlalchemy.sql",
    # ── PySide6 / Qt ──
    "PySide6.QtCore",
    "PySide6.QtWidgets",
    "PySide6.QtGui",
    "PySide6.QtSvg",
    "PySide6.QtSvgWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtPrintSupport",
    # ── ML — sentence-transformers ──
    "sentence_transformers",
    "sentence_transformers.cross_encoder",
    "sentence_transformers.util",
    # ── ML — transformers ──
    "transformers",
    "transformers.models.auto",
    "transformers.models.qwen2",
    "transformers.tokenization_utils",
    "transformers.tokenization_utils_fast",
    "transformers.pipelines",
    # ── ML — torch ──
    "torch",
    "torch.nn",
    "torch.nn.functional",
    "torch.utils",
    "torch.utils.data",
    # ── ML — FAISS ──
    "faiss",
    # ── ML — accelerate ──
    "accelerate",
    # ── 문서 처리 ──
    "fitz",           # PyMuPDF
    "fitz.utils",
    "docx",           # python-docx
    "docx.oxml",
    # ── 검색 ──
    "rank_bm25",
    "kss",
    # ── LangChain ──
    "langchain_text_splitters",
    # ── 기타 ──
    "numpy",
    "numpy.core",
    "packaging",
    "packaging.version",
    "yaml",
    "json",
    "sqlite3",
    "threading",
    "queue",
    "logging",
]


# ── 데이터 파일이 딸린 패키지 — 하위 모듈·바이너리·리소스를 통째로 포함 ──
#   mlx · mlx_lm : Metal 커널(mlx.metallib) — Apple Silicon LLM 실행
#   pymupdf      : layout/resources/onnx/*.yaml·onnx — 2.x 텍스트 추출이 읽는다 (없으면 업로드 시 Errno 2)
#   kss · pecab  : 한국어 문장 분리 사전 (*.arrow · *.npy) — 없으면 청커가 조용히 단순 분할로 떨어진다
#   jamo · kollocate · koparadigm · cmudict : kss 가 문서 처리 중 읽는 데이터 (json · 색인 · xlsx · dict)
#     → 목록은 개발 환경에서 문서 처리 경로를 실제로 돌리며 열린 파일을 감사 훅으로 기록해 뽑았다
binaries = []
try:
    from PyInstaller.utils.hooks import collect_all
    for _pkg in ("mlx", "mlx_lm", "pymupdf", "kss", "pecab",
                 "jamo", "kollocate", "koparadigm", "cmudict"):
        _d, _b, _h = collect_all(_pkg)
        if _pkg == "pymupdf":
            # 레이아웃 분석(ONNX ~50MB)은 쓰지 않는다 — get_text 결과는 동일(해시 비교 확인)하고
            # import 가 0.5s → 0.15s. pymupdf 는 layout 이 없으면 ImportError 를 잡고 그냥 넘어간다
            _d = [x for x in _d if "pymupdf/layout" not in x[0].replace("\\", "/")]
            _h = [m for m in _h if not m.startswith("pymupdf.layout")]
        datas += _d
        binaries += _b
        hiddenimports += _h
except Exception as _exc:   # mlx 미설치 빌드 → 앱은 transformers 경로로 동작
    print(f"[spec] MLX 포함 건너뜀: {_exc}")


# ── 제외 모듈 (빌드 크기 절감) ──────────────────────────────────────────────
excludes = [
    # 학습용 (런타임 불필요)
    "trl",
    "datasets",
    "evaluate",
    "peft",
    # 불필요한 Qt 모듈
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtLocation",
    "PySide6.QtMultimedia",
    "PySide6.QtNetworkAuth",
    "PySide6.QtPdf",
    "PySide6.QtPositioning",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtRemoteObjects",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtStateMachine",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
    "PySide6.QtXml",
    # 개발 도구
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    # PyMuPDF 2.0 이 함께 설치하는 레이아웃 분석 · LLM 변환 — 앱은 get_text 만 쓴다
    "pymupdf.layout",
    "pymupdf4llm",
    "onnxruntime",
    "tkinter",
    "_tkinter",
]


# ══ PyInstaller Analysis ═════════════════════════════════════════════════════
a = Analysis(
    [str(PROJECT_ROOT / "_entry.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SecondMind",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # macOS에서 UPX는 코드서명을 깨뜨릴 수 있음
    console=False,      # 터미널 창 완전 숨김
    disable_windowed_traceback=False,
    target_arch=None,   # None = 현재 아키텍처 (arm64 / x86_64 자동)
    codesign_identity=None,
    entitlements_file=None,
    argv_emulation=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="SecondMind",
)

# ── macOS .app 번들 래핑 ─────────────────────────────────────────────────────
app = BUNDLE(
    coll,
    name="SecondMind.app",
    icon="AppIcon.icns" if (PROJECT_ROOT / "AppIcon.icns").exists() else None,
    bundle_identifier="com.secondmind.app",
    version="1.0.0",
    info_plist={
        "CFBundleDisplayName":                  "SecondMind",
        "CFBundleName":                         "SecondMind",
        "CFBundleShortVersionString":           "1.0.0",
        "CFBundleVersion":                      "1",
        "LSMinimumSystemVersion":               "12.0",
        "NSHighResolutionCapable":              True,
        "NSSupportsAutomaticGraphicsSwitching": True,
        "NSAppleScriptEnabled":                 False,
        "LSApplicationCategoryType":            "public.app-category.education",
        # 문서 접근 권한 설명 (macOS 프라이버시)
        "NSDocumentsFolderUsageDescription":    "PDF 및 DOCX 문서를 읽고 검색합니다.",
        "NSDownloadsFolderUsageDescription":    "다운로드 폴더의 문서를 불러올 수 있습니다.",
        "NSDesktopFolderUsageDescription":      "바탕화면의 문서를 불러올 수 있습니다.",
        # Qt macOS 안정화 환경변수
        "LSEnvironment": {
            "OBJC_DISABLE_INITIALIZE_FORK_SAFETY": "YES",
            "QT_MAC_WANTS_LAYER":                  "1",
        },
    },
)
