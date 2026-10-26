"""eval/metrics.py — 집계 + baseline 비교 (stdlib only)."""
from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from eval.runner import RunResult


@dataclass
class Metrics:
    n: int = 0
    n_answer_pass: int = 0
    n_retrieval_pass: int = 0
    n_error: int = 0
    answer_accuracy: float = 0.0      # 0~1
    retrieval_recall: float = 0.0     # 0~1
    error_rate: float = 0.0           # 0~1
    latency_p50_ms: int = 0
    latency_p95_ms: int = 0
    latency_avg_ms: int = 0


def aggregate(results: List[RunResult]) -> Metrics:
    n = len(results)
    if n == 0:
        return Metrics()
    n_ans = sum(1 for r in results if r.answer_match and r.error is None)
    n_ret = sum(1 for r in results if r.retrieval_match and r.error is None)
    n_err = sum(1 for r in results if r.error is not None)
    latencies = sorted(r.latency_ms for r in results)
    return Metrics(
        n=n,
        n_answer_pass=n_ans,
        n_retrieval_pass=n_ret,
        n_error=n_err,
        answer_accuracy=n_ans / n,
        retrieval_recall=n_ret / n,
        error_rate=n_err / n,
        latency_p50_ms=_percentile(latencies, 50),
        latency_p95_ms=_percentile(latencies, 95),
        latency_avg_ms=sum(latencies) // max(1, n),
    )


def _percentile(sorted_vals: List[int], pct: int) -> int:
    if not sorted_vals:
        return 0
    k = (pct / 100.0) * (len(sorted_vals) - 1)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return int(sorted_vals[int(k)])
    d0 = sorted_vals[f] * (c - k)
    d1 = sorted_vals[c] * (k - f)
    return int(round(d0 + d1))


# ── Baseline I/O ────────────────────────────────────────────────────────────


def save_baseline(metrics: Metrics, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(asdict(metrics), f, ensure_ascii=False, indent=2)


def load_baseline(path: str) -> Optional[Metrics]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return Metrics(**data)


# ── 비교 ────────────────────────────────────────────────────────────────────


@dataclass
class DeltaReport:
    answer_accuracy_delta: float = 0.0     # 현재 - baseline, 0~1 단위
    retrieval_recall_delta: float = 0.0
    latency_p50_delta_ratio: float = 0.0   # (cur - base) / base
    failed_rules: List[str] = field(default_factory=list)
    has_baseline: bool = False


# 회귀 룰
ANSWER_DROP_FAIL_PCT = 5.0      # 5 %p 이상 떨어지면 FAIL
RETRIEVAL_DROP_FAIL_PCT = 5.0
LATENCY_GROWTH_WARN_RATIO = 0.30  # 30% 이상 느려지면 WARN


def compare(current: Metrics, baseline: Optional[Metrics]) -> DeltaReport:
    if baseline is None:
        return DeltaReport(has_baseline=False)
    report = DeltaReport(has_baseline=True)
    report.answer_accuracy_delta = current.answer_accuracy - baseline.answer_accuracy
    report.retrieval_recall_delta = current.retrieval_recall - baseline.retrieval_recall
    if baseline.latency_p50_ms > 0:
        report.latency_p50_delta_ratio = (
            current.latency_p50_ms - baseline.latency_p50_ms
        ) / baseline.latency_p50_ms

    if report.answer_accuracy_delta * 100 <= -ANSWER_DROP_FAIL_PCT:
        report.failed_rules.append(
            f"answer_accuracy 하락 {report.answer_accuracy_delta * 100:+.1f}%p (임계 -{ANSWER_DROP_FAIL_PCT}%p)"
        )
    if report.retrieval_recall_delta * 100 <= -RETRIEVAL_DROP_FAIL_PCT:
        report.failed_rules.append(
            f"retrieval_recall 하락 {report.retrieval_recall_delta * 100:+.1f}%p (임계 -{RETRIEVAL_DROP_FAIL_PCT}%p)"
        )
    return report


# ── 사람용 출력 ─────────────────────────────────────────────────────────────


def format_metrics_table(m: Metrics) -> str:
    lines = [
        "─" * 45,
        f"answer_accuracy  : {m.answer_accuracy * 100:5.1f}% ({m.n_answer_pass}/{m.n})",
        f"retrieval_recall : {m.retrieval_recall * 100:5.1f}% ({m.n_retrieval_pass}/{m.n})",
        f"error_rate       : {m.error_rate * 100:5.1f}%  ({m.n_error}/{m.n})",
        f"latency_p50_ms   : {m.latency_p50_ms:>6}",
        f"latency_p95_ms   : {m.latency_p95_ms:>6}",
        f"latency_avg_ms   : {m.latency_avg_ms:>6}",
        "─" * 45,
    ]
    return "\n".join(lines)


def format_delta(report: DeltaReport) -> str:
    if not report.has_baseline:
        return "(baseline 없음 — 첫 실행을 baseline 으로 저장하려면 --update-baseline)"
    lines = [
        f"answer_accuracy  Δ {report.answer_accuracy_delta * 100:+5.1f}%p",
        f"retrieval_recall Δ {report.retrieval_recall_delta * 100:+5.1f}%p",
        f"latency_p50      Δ {report.latency_p50_delta_ratio * 100:+5.1f}%",
    ]
    if report.failed_rules:
        lines.append("FAIL:")
        lines.extend(f"  - {r}" for r in report.failed_rules)
    else:
        lines.append("PASS — 회귀 없음")
    return "\n".join(lines)
