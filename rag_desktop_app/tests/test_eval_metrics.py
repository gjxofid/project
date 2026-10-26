"""PLAN_10 — eval.metrics 단위 테스트."""
from __future__ import annotations

import json
import os
import tempfile

from eval.metrics import (
    Metrics, aggregate, compare,
    save_baseline, load_baseline,
    format_metrics_table, format_delta,
)
from eval.runner import RunResult


def _r(
    item_id="q",
    answer_match=True,
    retrieval_match=True,
    latency_ms=100,
    error=None,
):
    return RunResult(
        item_id=item_id,
        question="?",
        answer_match=answer_match,
        retrieval_match=retrieval_match,
        latency_ms=latency_ms,
        error=error,
    )


def test_aggregate_empty():
    m = aggregate([])
    assert m.n == 0
    assert m.answer_accuracy == 0.0


def test_aggregate_all_pass():
    results = [_r(latency_ms=lat) for lat in [100, 200, 300, 400, 500]]
    m = aggregate(results)
    assert m.n == 5
    assert m.n_answer_pass == 5
    assert m.answer_accuracy == 1.0
    assert m.retrieval_recall == 1.0
    assert m.error_rate == 0.0
    assert m.latency_p50_ms == 300
    assert m.latency_avg_ms == 300


def test_aggregate_mixed():
    results = [
        _r(answer_match=True,  retrieval_match=True),
        _r(answer_match=False, retrieval_match=True),
        _r(answer_match=True,  retrieval_match=False),
        _r(answer_match=False, retrieval_match=False, error="boom"),
    ]
    m = aggregate(results)
    assert m.n == 4
    assert m.n_answer_pass == 2          # 2/4
    assert m.n_retrieval_pass == 2
    assert m.n_error == 1
    assert m.answer_accuracy == 0.5
    assert m.retrieval_recall == 0.5
    assert m.error_rate == 0.25


def test_aggregate_error_excluded_from_pass_counts():
    """error 가 있으면 answer/retrieval_pass 카운트에서 제외돼야 한다."""
    results = [
        _r(answer_match=True, retrieval_match=True, error="x"),
        _r(answer_match=True, retrieval_match=True),
    ]
    m = aggregate(results)
    assert m.n_answer_pass == 1
    assert m.n_retrieval_pass == 1


def test_percentile_p95():
    results = [_r(latency_ms=lat) for lat in range(1, 101)]  # 1..100
    m = aggregate(results)
    # p95 of 1..100 ≈ 95~96
    assert 94 <= m.latency_p95_ms <= 96


def test_baseline_roundtrip(tmp_path):
    m = Metrics(n=10, answer_accuracy=0.8, retrieval_recall=0.9, latency_p50_ms=1200)
    path = str(tmp_path / "baseline.json")
    save_baseline(m, path)
    loaded = load_baseline(path)
    assert loaded.answer_accuracy == 0.8
    assert loaded.latency_p50_ms == 1200


def test_compare_no_baseline():
    cur = Metrics(answer_accuracy=0.8)
    rep = compare(cur, None)
    assert rep.has_baseline is False
    assert rep.failed_rules == []


def test_compare_pass_when_within_tolerance():
    base = Metrics(answer_accuracy=0.80, retrieval_recall=0.80, latency_p50_ms=1000)
    cur  = Metrics(answer_accuracy=0.78, retrieval_recall=0.79, latency_p50_ms=1100)
    rep = compare(cur, base)
    assert rep.has_baseline is True
    assert rep.failed_rules == []


def test_compare_fail_on_answer_drop():
    base = Metrics(answer_accuracy=0.90)
    cur  = Metrics(answer_accuracy=0.80)  # -10 %p
    rep = compare(cur, base)
    assert any("answer_accuracy" in r for r in rep.failed_rules)


def test_compare_fail_on_retrieval_drop():
    base = Metrics(retrieval_recall=0.90)
    cur  = Metrics(retrieval_recall=0.84)  # -6 %p
    rep = compare(cur, base)
    assert any("retrieval_recall" in r for r in rep.failed_rules)


def test_format_metrics_table_smoke():
    m = Metrics(n=10, n_answer_pass=8, answer_accuracy=0.8,
                latency_p50_ms=1180, latency_p95_ms=2440, latency_avg_ms=1500)
    s = format_metrics_table(m)
    assert "answer_accuracy" in s
    assert "80.0%" in s


def test_format_delta_smoke():
    base = Metrics(answer_accuracy=0.80, retrieval_recall=0.80, latency_p50_ms=1000)
    cur  = Metrics(answer_accuracy=0.82, retrieval_recall=0.79, latency_p50_ms=1100)
    rep = compare(cur, base)
    s = format_delta(rep)
    assert "answer_accuracy" in s
    assert "PASS" in s
