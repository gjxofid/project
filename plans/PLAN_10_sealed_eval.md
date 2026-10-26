# 10 — Sealed Eval (회귀 안전망)

> 작성: 2026-05-20
> 복사: 2026-05-21 — 2026_2 폴더로 이전
> 원본: `~/Desktop/2026/rag_desktop_app/PLAN_10_sealed_eval.md`
> **상태: 코드 ✅ (이전 폴더). 이 폴더로 옮길 때 import 경로 확인.**

---

## 0. 한 줄 요약

`python -m eval.cli` 한 줄로 골든셋 30문항을 RAG 파이프라인에 통과시켜 메트릭 표 출력. 검색·Q&A·요약 튜닝은 이 메트릭이 떨어지지 않는 한에서만 채택.

---

## 1. 골든셋 (yaml) 형식

```yaml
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
```

- `expected_answer_any` — 답변에 *최소 1개* 포함되면 정답. 대소문자 무시.
- `expected_doc_ids` — 검색 결과에 *최소 1개* 포함되어야 retrieval 통과.
- `max_latency_ms` — 초과 시 *경고* (실패 아님).

---

## 2. 메트릭

| 메트릭 | 정의 |
|---|---|
| `answer_accuracy` | `expected_answer_any` 중 1개 이상 포함 비율 |
| `retrieval_recall@k` | top-k 청크의 doc_id 와 `expected_doc_ids` 교집합 ≥ 1 비율 |
| `latency_p50_ms` | 중앙값 |
| `latency_p95_ms` | 95 퍼센타일 |
| `error_rate` | 예외/타임아웃 비율 |

회귀 룰: `answer_accuracy` 또는 `retrieval_recall` 가 5%p 이상 하락 → FAIL.

---

## 3. 파일 (이 폴더 기준)

| 파일 | 역할 |
|---|---|
| `rag_desktop_app/eval/loader.py` | 골든셋 yaml 로더 (PyYAML 옵션 + stdlib 폴백) |
| `rag_desktop_app/eval/runner.py` | `run_one`, `run_all`, 타이밍 |
| `rag_desktop_app/eval/metrics.py` | 집계, p50/p95, baseline 비교 |
| `rag_desktop_app/eval/cli.py` | `python -m eval.cli` 진입점 |
| `rag_desktop_app/eval/golden_v0.yaml` | 10 시드 |
| `rag_desktop_app/tests/test_eval_*.py` | 30 케이스 |

**모듈 분리 원칙**: `eval/` 은 *서비스 의존성 0* — search_fn / answer_fn 콜백만 받음.

---

## 4. 체크리스트

- [x] T1~T10 — 코드 + 30/30 PASS (이전 폴더에서 확인)
- [ ] T11 — 사용자 자료로 골든셋 30개 채움 → `--update-baseline`
- [ ] **T12 (NEW)** — 2026_2 폴더로 옮긴 후 `pytest tests/test_eval_*.py` 30/30 PASS 재확인

---

## 5. CLI 사용 예

```bash
$ cd ~/Desktop/2026_2/rag_desktop_app
$ python -m eval.cli                  # 메트릭 표
$ python -m eval.cli --update-baseline # baseline 갱신
$ python -m eval.cli --check          # 회귀 판정
```

---

*상태: 이전 폴더에서 검증 완료. 본 폴더로 옮길 때 import 경로만 점검.*
