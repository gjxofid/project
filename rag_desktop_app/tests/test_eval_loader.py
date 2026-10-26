"""PLAN_10 — eval.loader 단위 테스트.

stdlib 폴백 파서 검증 (PyYAML 비의존). PyYAML 이 설치돼 있어도 결과는 동일해야 함.
"""
from __future__ import annotations

import os
import tempfile

import pytest

from eval import loader


YAML_OK = """\
version: 1
created: "2026-05-20"
items:
  - id: q001
    question: "광합성의 명반응은 어디에서 일어나는가?"
    expected_answer_any:
      - "틸라코이드"
      - "thylakoid"
    expected_doc_ids: [12, 34]
    max_latency_ms: 30000
    tags: [biology, basic]
  - id: q002
    question: "DNA 복제는 어느 시기에 일어나는가?"
    expected_answer_any: ["S기"]
    expected_doc_ids: []
    tags: []
"""


def _write_tmp(text: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".yaml")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def test_load_golden_basic_two_items():
    path = _write_tmp(YAML_OK)
    try:
        gs = loader.load_golden(path)
    finally:
        os.unlink(path)
    assert gs.version == 1
    assert len(gs.items) == 2

    q1 = gs.items[0]
    assert q1.id == "q001"
    assert "광합성" in q1.question
    assert q1.expected_answer_any == ["틸라코이드", "thylakoid"]
    assert q1.expected_doc_ids == [12, 34]
    assert q1.max_latency_ms == 30000
    assert q1.tags == ["biology", "basic"]

    q2 = gs.items[1]
    assert q2.expected_answer_any == ["S기"]
    assert q2.expected_doc_ids == []
    assert q2.max_latency_ms == 30000  # default
    assert q2.tags == []


def test_load_golden_missing_file_raises():
    with pytest.raises(loader.GoldenParseError):
        loader.load_golden("/nonexistent/path/to/golden.yaml")


def test_load_golden_duplicate_id_raises():
    path = _write_tmp(
        "version: 1\n"
        "items:\n"
        "  - id: q001\n"
        "    question: \"q?\"\n"
        "  - id: q001\n"
        "    question: \"q?\"\n"
    )
    try:
        with pytest.raises(loader.GoldenParseError):
            loader.load_golden(path)
    finally:
        os.unlink(path)


def test_load_golden_missing_required_field():
    path = _write_tmp(
        "version: 1\n"
        "items:\n"
        "  - id: q001\n"   # question 없음
    )
    try:
        with pytest.raises(loader.GoldenParseError):
            loader.load_golden(path)
    finally:
        os.unlink(path)


def test_load_golden_empty_items_ok():
    path = _write_tmp("version: 1\nitems:\n")
    try:
        gs = loader.load_golden(path)
        assert gs.items == []
    finally:
        os.unlink(path)


def test_load_golden_v0_seed_loads():
    """리포 안의 v0 시드를 그대로 파싱할 수 있어야 한다."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    seed = os.path.join(here, "eval", "golden_v0.yaml")
    gs = loader.load_golden(seed)
    assert gs.version == 1
    assert len(gs.items) == 10
    assert gs.items[0].id == "q001"
    assert "틸라코이드" in gs.items[0].expected_answer_any
