"""eval/loader.py — 골든셋 YAML 파서 (stdlib only).

PyYAML 이 있으면 사용, 없으면 우리 포맷 전용 미니 파서 사용.
지원 포맷 (한정):

    version: 1
    created: 2026-05-20
    items:
      - id: q001
        question: "광합성의 명반응은 어디에서 일어나는가?"
        expected_answer_any:
          - "틸라코이드"
          - "thylakoid"
        expected_doc_ids: [12]
        max_latency_ms: 30000
        tags: [biology, basic]
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# ── 데이터 클래스 ────────────────────────────────────────────────────────────


@dataclass
class GoldenItem:
    id: str
    question: str
    expected_answer_any: List[str] = field(default_factory=list)
    expected_doc_ids: List[int] = field(default_factory=list)
    max_latency_ms: int = 30000
    tags: List[str] = field(default_factory=list)


@dataclass
class GoldenSet:
    version: int
    items: List[GoldenItem]
    created: Optional[str] = None


# ── 파서 ────────────────────────────────────────────────────────────────────


class GoldenParseError(ValueError):
    pass


def load_golden(path: str) -> GoldenSet:
    """YAML 골든셋을 로드한다. PyYAML 우선, 없으면 fallback 파서."""
    if not os.path.exists(path):
        raise GoldenParseError(f"골든셋 파일 없음: {path}")
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text)
    except ImportError:
        data = _mini_yaml_parse(text)
    if not isinstance(data, dict):
        raise GoldenParseError("YAML 최상위는 매핑이어야 함")
    return _to_golden_set(data)


def _to_golden_set(data: Dict[str, Any]) -> GoldenSet:
    if "items" not in data:
        raise GoldenParseError("'items' 키 누락")
    items_raw = data["items"] or []
    items: List[GoldenItem] = []
    seen_ids = set()
    for i, raw in enumerate(items_raw):
        if not isinstance(raw, dict):
            raise GoldenParseError(f"items[{i}] 는 매핑이어야 함")
        if "id" not in raw or "question" not in raw:
            raise GoldenParseError(f"items[{i}] id/question 누락")
        item = GoldenItem(
            id=str(raw["id"]),
            question=str(raw["question"]),
            expected_answer_any=_as_str_list(raw.get("expected_answer_any", [])),
            expected_doc_ids=_as_int_list(raw.get("expected_doc_ids", [])),
            max_latency_ms=int(raw.get("max_latency_ms", 30000)),
            tags=_as_str_list(raw.get("tags", [])),
        )
        if item.id in seen_ids:
            raise GoldenParseError(f"중복 id: {item.id}")
        seen_ids.add(item.id)
        items.append(item)
    return GoldenSet(
        version=int(data.get("version", 1)),
        items=items,
        created=str(data.get("created")) if data.get("created") is not None else None,
    )


def _as_str_list(x: Any) -> List[str]:
    if x is None:
        return []
    if isinstance(x, list):
        return [str(v) for v in x]
    return [str(x)]


def _as_int_list(x: Any) -> List[int]:
    if x is None:
        return []
    if isinstance(x, list):
        return [int(v) for v in x]
    return [int(x)]


# ── stdlib 폴백 미니 파서 ───────────────────────────────────────────────────
# 우리 포맷 전용. 일반 YAML 호환 아님.


def _mini_yaml_parse(text: str) -> Dict[str, Any]:
    """우리 골든셋 포맷만 파싱하는 경량 파서.

    지원:
    - top-level scalar: `key: value`
    - top-level list of mappings under `items:` (각 item 은 `- key: value` 로 시작)
    - 리스트 인라인 `[a, b]` (숫자/식별자/문자열)
    - 리스트 블록 `key:\\n  - "a"\\n  - "b"`
    """
    lines = [ln for ln in text.splitlines() if not _is_blank_or_comment(ln)]
    root: Dict[str, Any] = {}
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.startswith(" "):
            raise GoldenParseError(f"top-level 들여쓰기 오류: {line!r}")
        if line.rstrip() == "items:":
            items, consumed = _parse_items_block(lines[i + 1 :])
            root["items"] = items
            i += 1 + consumed
            continue
        key, value = _split_kv(line)
        root[key] = _parse_scalar_or_inline(value)
        i += 1
    return root


def _is_blank_or_comment(line: str) -> bool:
    s = line.strip()
    return s == "" or s.startswith("#")


def _split_kv(line: str):
    if ":" not in line:
        raise GoldenParseError(f"key:value 형식 오류: {line!r}")
    k, v = line.split(":", 1)
    return k.strip(), v.strip()


def _parse_scalar_or_inline(v: str) -> Any:
    if v == "":
        return None
    if v.startswith("[") and v.endswith("]"):
        body = v[1:-1].strip()
        if not body:
            return []
        return [_coerce(tok.strip()) for tok in _split_inline(body)]
    return _coerce(v)


def _split_inline(body: str) -> List[str]:
    out, buf, in_str, quote = [], [], False, ""
    for ch in body:
        if in_str:
            buf.append(ch)
            if ch == quote:
                in_str = False
        elif ch in ('"', "'"):
            in_str = True
            quote = ch
            buf.append(ch)
        elif ch == ",":
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        out.append("".join(buf))
    return out


def _coerce(tok: str) -> Any:
    s = tok.strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    return s


def _parse_items_block(rest: List[str]):
    """items: 아래의 `- key: value` 블록을 매핑 리스트로 변환."""
    items: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    i = 0
    pending_list_key: Optional[str] = None
    pending_list_indent: Optional[int] = None
    n = len(rest)
    while i < n:
        line = rest[i]
        if not line.startswith(" "):
            break  # top-level 로 복귀
        stripped = line.lstrip(" ")
        indent = len(line) - len(stripped)

        # 리스트 블록 수집 중이면 우선 처리
        if pending_list_key is not None:
            if stripped.startswith("- ") and indent > (pending_list_indent or 0):
                cur[pending_list_key].append(_coerce(stripped[2:].strip()))
                i += 1
                continue
            else:
                pending_list_key = None
                pending_list_indent = None

        if stripped.startswith("- "):
            cur = {}
            items.append(cur)
            first = stripped[2:].strip()
            if first:
                k, v = _split_kv(first)
                cur[k] = _parse_scalar_or_inline(v)
            i += 1
            continue

        if cur is None:
            raise GoldenParseError(f"items 항목 시작(`- `) 누락: {line!r}")
        k, v = _split_kv(stripped)
        if v == "":
            cur[k] = []
            pending_list_key = k
            pending_list_indent = indent
        else:
            cur[k] = _parse_scalar_or_inline(v)
        i += 1
    return items, i
