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
    # Q&A 에 넣을 검색 청크 수. 청커가 슬라이드·표를 120토큰으로 잘게 나누면서 5개로는 근거가 모자랐다.
    # 실측 (골든셋 eval/golden_docusearch.yaml): 5개 50% → 10개 70%, 응답 중앙값 5.7s (예전 청크·5개: 60%, 5.5s)
    "rag_top_k": 10,
    # ── PLAN_08: Counter-Question Engine (반문 엔진) ──
    "disambiguate_enabled": True,
    "disambiguate_max_tokens": 12,   # 이 sub-token 수 이하의 질문만 발동
    "disambiguate_max_nouns":  3,    # 이 명사 추정치 이하의 질문만 발동
    "max_file_size_mb": 50,
}


def local_first(load, *args, **kwargs):
    """모델 캐시에 있으면 네트워크 없이 바로 불러오고, 없을 때(첫 실행)만 내려받는다.

    huggingface 계열 로더는 기본적으로 매번 서버에 최신 여부를 묻는다 — 오프라인이면 5번 재시도
    (약 30초+) 뒤에야 캐시를 쓰고, 온라인이어도 외부로 요청이 나간다. load = SentenceTransformer ·
    from_pretrained · snapshot_download 처럼 local_files_only 를 받는 함수.
    """
    try:
        return load(*args, local_files_only=True, **kwargs)
    except Exception:
        return load(*args, **kwargs)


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
    """현재 설정을 settings.json에 저장 (임시 파일 → rename으로 원자적 쓰기)"""
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    os.replace(tmp, SETTINGS_FILE)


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
DISAMBIGUATE_MAX_TOKENS: int = int(_settings.get("disambiguate_max_tokens", 12))
DISAMBIGUATE_MAX_NOUNS: int = int(_settings.get("disambiguate_max_nouns", 3))
MAX_FILE_SIZE_MB: int = _settings["max_file_size_mb"]
