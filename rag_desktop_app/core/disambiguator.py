"""
질문 모호성 해소 (Counter-Question Engine) — PLAN_08

짧고 명사 적은 질문에 대해 답변 전에 3가지 해석 후보를 제안.
사용자가 1클릭으로 final_question 을 확정 → 잘못된 전제 차단.

발동 조건 (전부 충족):
  1. 임베더 sub-token 수 ≤ DISAMBIGUATE_MAX_TOKENS
  2. 명사 추정치 ≤ DISAMBIGUATE_MAX_NOUNS
  3. disambiguate_enabled=True (config)

LLM 호출은 기존 core.local_llm.generate 를 재사용.
JSON 파싱 실패 시 정규식 fallback. 그래도 실패하면 발동하지 않음.
"""
from __future__ import annotations

import json
import re
from typing import List, Optional


# ── 설정 로드 (lazy) ────────────────────────────────────────────────────────

def _config():
    """config 모듈에서 반문 엔진 관련 상수를 읽어옴. 실패 시 기본값."""
    try:
        from config import load_settings
        s = load_settings()
        return {
            "enabled":    bool(s.get("disambiguate_enabled", True)),
            "max_tokens": int(s.get("disambiguate_max_tokens", 12)),
            "max_nouns":  int(s.get("disambiguate_max_nouns", 3)),
        }
    except Exception:
        return {"enabled": True, "max_tokens": 12, "max_nouns": 3}


# ── 휴리스틱 ────────────────────────────────────────────────────────────────

_PARTICLE_RE = re.compile(
    r"(은|는|이|가|을|를|에|에서|에게|로|으로|와|과|도|만|의|보다|까지|부터|"
    r"이다|입니다|하다|합니다|돼|돼요|되|되요|인가|인지|일까|할까|하지|뭐|"
    r"\?|!|\.|,)$"
)
_KOREAN_RE = re.compile(r"[\uAC00-\uD7A3]+")


def _estimate_noun_count(text: str) -> int:
    """
    형태소 분석기 없이 명사 추정 — 공백 분리 후 조사/어미 제거 + 한글 블록만 카운트.
    완벽하지 않지만 발동 조건 1차 게이트로는 충분.
    """
    if not text:
        return 0
    candidates: List[str] = []
    for token in text.split():
        # 한글 블록만 (영문/숫자 단독은 건너뜀 — 명사가 아닐 가능성 ↑)
        for m in _KOREAN_RE.findall(token):
            stem = _PARTICLE_RE.sub("", m)
            if len(stem) >= 2:  # 1자 명사는 의문사("뭐", "왜") 제외 목적
                candidates.append(stem)
    # 중복 제거 — 같은 명사 반복은 1개로
    return len(set(candidates))


def _count_subtokens(text: str) -> int:
    """임베더 sub-token 수 — chunker._tokenize_count 재사용 (실패 시 공백 split)."""
    try:
        from core.chunker import _tokenize_count
        return _tokenize_count(text)
    except Exception:
        return len(text.split())


# ── 공개 API ────────────────────────────────────────────────────────────────

def should_offer(question: str) -> bool:
    """반문 엔진 발동 여부 판단."""
    if not question or not question.strip():
        return False
    cfg = _config()
    if not cfg["enabled"]:
        return False
    if _count_subtokens(question) > cfg["max_tokens"]:
        return False
    if _estimate_noun_count(question) > cfg["max_nouns"]:
        return False
    return True


# ── 프롬프트 ────────────────────────────────────────────────────────────────

_PROMPT = """다음 짧은 한국어 질문을 사용자가 의도했을 가능성이 높은 3가지 해석으로 다시 쓰세요.
조건:
- 각 해석은 한 문장, 25자 이내, 한국어.
- 첫 번째는 가장 가능성 높은 해석.
- 출력은 반드시 다음 JSON 형식만, 다른 텍스트 금지:
  {{"candidates": ["...", "...", "..."]}}

원 질문: "{question}"

JSON:"""


def _parse_candidates(raw: str) -> List[str]:
    """LLM 출력에서 3개 해석 추출. JSON 우선, 실패 시 정규식 fallback."""
    if not raw:
        return []

    # 1) JSON 파싱
    # ```json ... ``` 코드블록도 감싸진 경우 처리
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # 첫 { 부터 마지막 } 까지만 잘라내기
    m = re.search(r"\{[\s\S]*\}", cleaned)
    if m:
        try:
            obj = json.loads(m.group(0))
            cands = obj.get("candidates", [])
            cands = [str(c).strip() for c in cands if str(c).strip()]
            if len(cands) >= 2:
                return cands[:3]
        except (json.JSONDecodeError, AttributeError, TypeError):
            pass

    # 2) 정규식 fallback — 따옴표로 감싸진 문자열 추출
    quoted = re.findall(r'"([^"]{2,60})"', raw)
    quoted = [q.strip() for q in quoted if q.strip()]
    # 첫 토큰이 "candidates" 같은 키일 수 있으니 제외
    quoted = [q for q in quoted if q.lower() not in ("candidates",)]
    if len(quoted) >= 2:
        return quoted[:3]

    return []


def propose(question: str, max_new_tokens: int = 180) -> List[str]:
    """
    LLM 1-pass 로 해석 후보 ≤3개 생성. 실패 시 빈 리스트.
    호출자는 빈 리스트면 원본 질문으로 그대로 진행해야 함.
    """
    try:
        from core.local_llm import generate
    except Exception:
        return []

    prompt = _PROMPT.format(question=question)
    try:
        raw = generate(prompt, max_new_tokens=max_new_tokens)
    except Exception:
        return []

    return _parse_candidates(raw)


# ── 테스트 유틸 (단위테스트에서 LLM 주입) ────────────────────────────────────

def parse_candidates_for_test(raw: str) -> List[str]:
    """테스트용 alias — 내부 _parse_candidates 노출."""
    return _parse_candidates(raw)
