"""eval/cli.py — `python -m eval.cli` 진입점.

실제 services.search_service / services.rag_service 를 호출한다.
ML 패키지가 없는 환경에서는 import 시 즉시 실패하므로, *사용자 환경* 전용.

옵션:
  --golden PATH         (default: eval/golden_docusearch.yaml)
  --baseline PATH       (default: eval/baseline_docusearch.json)
  --update-baseline     실행 결과를 baseline 으로 저장
  --check               baseline 대비 회귀가 있으면 exit code 1
  --top-k N             검색 top-k (default: 설정의 rag_top_k — 앱 Q&A 와 같은 값)
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import List

# 자신의 상위 디렉터리를 sys.path 에 (python -m eval.cli 형태일 때 필요 없음, 안전망)
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from eval.loader import load_golden  # noqa: E402
from eval.runner import run_all, RunResult  # noqa: E402
from eval.metrics import (  # noqa: E402
    aggregate, compare, load_baseline, save_baseline,
    format_metrics_table, format_delta,
)


def _build_search_fn(top_k: int):
    from services.search_service import search

    def _fn(q: str) -> List[int]:
        results = search(q, top_k=top_k)
        return [c.document_id for c in results]
    return _fn


def _build_answer_fn(top_k: int):
    from services.search_service import search
    from services.rag_service import answer as rag_answer

    def _fn(q: str) -> str:
        chunks = search(q, top_k=top_k)
        return rag_answer(q, chunks).answer
    return _fn


def _print_progress(i: int, total: int, r: RunResult) -> None:
    mark = "✓" if r.passed else "✗"
    err = f" — {r.error.splitlines()[0]}" if r.error else ""
    miss = ""
    if not r.error and not r.answer_match:
        miss = " — answer mismatch"
    print(f"[{i:02d}/{total:02d}] {r.item_id} ... {mark} ({r.latency_ms}ms){miss}{err}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="eval.cli", description="Sealed Eval runner")
    p.add_argument("--golden", default=os.path.join(_HERE, "golden_docusearch.yaml"))
    p.add_argument("--baseline", default=os.path.join(_HERE, "baseline_docusearch.json"))  # 기본 골든셋의 기준점
    p.add_argument("--update-baseline", action="store_true")
    p.add_argument("--check", action="store_true")
    from config import load_settings
    p.add_argument("--top-k", type=int, default=load_settings()["rag_top_k"])   # 앱 Q&A 와 같은 값
    args = p.parse_args(argv)

    gs = load_golden(args.golden)
    print(f"골든셋 로드: {args.golden} (v{gs.version}, {len(gs.items)}문항)\n")

    search_fn = _build_search_fn(args.top_k)
    answer_fn = _build_answer_fn(args.top_k)

    results = run_all(gs.items, search_fn, answer_fn, on_progress=_print_progress)
    metrics = aggregate(results)
    print()
    print(format_metrics_table(metrics))

    baseline = load_baseline(args.baseline)
    report = compare(metrics, baseline)
    print()
    print(format_delta(report))

    if args.update_baseline:
        save_baseline(metrics, args.baseline)
        print(f"\nbaseline 갱신: {args.baseline}")

    if args.check and report.failed_rules:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
