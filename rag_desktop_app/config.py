import os
import sys
import json
from pathlib import Path

# ── 실행 환경 감지 ──────────────────────────────────────────────────────────
# PyInstaller 번들(.app)로 실행 중이면 True
_FROZEN: bool = getattr(sys, "frozen", False)

if _FROZEN:
    # .app 번들: 읽기 전용 리소스는 _MEIPASS, 쓰기 가능 데이터는 ~/Library
    _RESOURCE_BASE = Path(sys._MEIPASS)   # type: ignore[attr-defined]
    _USER_DATA_BASE = (
        Path.home() / "Library" / "Application Support" / "SecondMind"
    )
    # HuggingFace / sentence-transformers 캐시도 사용자 데이터 디렉토리로 통일
    _hf_cache = str(_USER_DATA_BASE / "hf_cache")
    os.environ.setdefault("HF_HOME", _hf_cache)
    os.environ.setdefault("TRANSFORMERS_CACHE", _hf_cache)
    os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", _hf_cache)
else:
    # 개발 환경: 기존 동작 그대로
    _RESOURCE_BASE = Path(__file__).parent
    _USER_DATA_BASE = Path(__file__).parent / "data"

# 프로그램 루트 디렉토리 (코드 리소스 위치, frozen 시 _MEIPASS)
BASE_DIR = _RESOURCE_BASE

# 데이터 저장 경로 (읽기/쓰기 모두 _USER_DATA_BASE 아래)
DATA_DIR    = _USER_DATA_BASE
UPLOADS_DIR = _USER_DATA_BASE / "uploads"
INDEXES_DIR = _USER_DATA_BASE / "indexes"
MODELS_DIR  = _USER_DATA_BASE / "models"
DB_PATH     = _USER_DATA_BASE / "rag_system.db"

# 디렉토리 자동 생성
for d in [UPLOADS_DIR, INDEXES_DIR, MODELS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# 데이터베이스 URL
DATABASE_URL = f"sqlite:///{DB_PATH}"

# 지원 확장자 (변경 불가)
SUPPORTED_EXTENSIONS = {".pdf", ".docx"}

# ── settings.json 기반 런타임 설정 ──
# 설정 파일도 사용자 데이터 디렉토리에 저장 (frozen/dev 공통)
SETTINGS_FILE = _USER_DATA_BASE / "settings.json"

_DEFAULTS = {
    "llm_model_name": "Qwen/Qwen2.5-3B-Instruct",
    "embedding_model_name": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "llm_max_new_tokens": 1024,
    # ── 모델 한도 정렬 (PLAN_07) ──
    # 임베더 MiniLM-L12-v2 의 max_seq_length = 128 sub-token.
    # CHUNK_SIZE 는 sub-token 단위로 측정되며, 안전 마진 8 을 두어 120 으로 고정.
    "chunk_size": 120,
    "chunk_overlap": 24,             # 20% 비율 유지
    "embedding_max_tokens": 128,     # 임베더 하드 한도 (검증용)
    "llm_context_budget": 6000,      # Qwen2.5-3B sweet spot (8K 중 6K 활용)
    "rag_context_reserve": 1500,     # 프롬프트 템플릿+질문+답변 슬랙
    "top_k_default": 5,              # search_service 가 동적으로 늘림 (fallback 값)
    # ── PLAN_08: Counter-Question Engine (반문 엔진) ──
    "disambiguate_enabled": True,
    "disambiguate_max_tokens": 12,   # 이 sub-token 수 이하의 질문만 발동
    "disambiguate_max_nouns":  3,    # 이 명사 추정치 이하의 질문만 발동
    "max_file_size_mb": 50,
    "summary_max_chunks": 200,
}


def load_settings() -> dict:
    """settings.json이 있으면 로드하여 기본값에 덮어씀"""
    settings = dict(_DEFAULTS)
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            settings.update(saved)
        except (json.JSONDecodeError, OSError):
            pass
    return settings


def save_settings(settings: dict):
    """현재 설정을 settings.json에 저장"""
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)


# 모듈 로드 시 설정 적용
_settings = load_settings()

LLM_MODEL_NAME: str = _settings["llm_model_name"]
EMBEDDING_MODEL_NAME: str = _settings["embedding_model_name"]
LLM_MAX_NEW_TOKENS: int = _settings["llm_max_new_tokens"]
CHUNK_SIZE: int = _settings["chunk_size"]
CHUNK_OVERLAP: int = _settings["chunk_overlap"]
EMBEDDING_MAX_TOKENS: int = _settings.get("embedding_max_tokens", 128)
LLM_CONTEXT_BUDGET: int = _settings.get("llm_context_budget", 6000)
RAG_CONTEXT_RESERVE: int = _settings.get("rag_context_reserve", 1500)
TOP_K_DEFAULT: int = _settings["top_k_default"]
DISAMBIGUATE_ENABLED: bool = bool(_settings.get("disambiguate_enabled", True))
DISAMBIGUATE_MAX_TOKENS: int = int(_settings.get("disambiguate_max_tokens", 12))
DISAMBIGUATE_MAX_NOUNS: int = int(_settings.get("disambiguate_max_nouns", 3))
MAX_FILE_SIZE_MB: int = _settings["max_file_size_mb"]
SUMMARY_MAX_CHUNKS: int = _settings["summary_max_chunks"]
