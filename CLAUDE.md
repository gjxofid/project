# CLAUDE.md — 2026_2 (SecondMind 재시작 폴더)

> 부모 헌법: `~/Desktop/2026/CLAUDE.md` (그대로 상속).
> 이 파일은 *이 폴더에만* 적용되는 추가 규칙.

---

## 1. 이 폴더의 단 한 가지 목적

> **PLAN_09 로드맵 (W1~W4) 을 깨끗하게 끝낸다.** 이전 폴더의 어수선함을 가져오지 않는다.
> 퀴즈 카드·카드 풀이·SM-2·알림·보안 볼트는 삭제됨 — 다시 만들지 않는다.

---

## 2. 강한 규칙 (이전 폴더와 차별점)

1. **계획서는 `plans/` 안에만 둔다.** 루트에 `PLAN_*.md` 만들지 않는다.
2. **진입점은 하나.** `python -m gui.main` 또는 `python -m eval.cli` 만 사용자 진입점. 다른 `__main__` 만들지 않는다.
3. **archive 금지.** 이 폴더 안에는 `archive/` 하위 폴더를 만들지 않는다 — 잘못 만든 파일은 *지우거나, 이전 폴더로 보낸다*.
4. **README 1개.** `START_HERE.md` 가 유일한 안내문. 다른 안내문 만들지 않는다.
5. **테스트 위치 고정.** `tests/test_*.py` 만. `tests/integration/`, `tests/unit/` 같은 서브폴더 안 만든다.

---

## 3. 의존성 정책

- ML 패키지 (`torch`, `transformers`, `faiss`, `sentence-transformers`) 가 *없어도* `pytest` 의 ≥ 80% 가 통과해야 한다.
- 로직은 Qt 비의존으로 분리한다 (`core/file_creator.py`, `services/contact_service.py`). 위젯은 입력·표시만.

---

## 4. 작업 순서 (Claude 가 따를 것)

1. `START_HERE.md` §1 로 현재 위치 확인.
2. 해당 `plans/PLAN_*.md` 의 체크리스트를 *이 폴더 안에서* 수행.
3. 끝나면 `pytest -q` 한 줄로 전체 PASS 재확인.

---

## 5. 사용자 응답 톤 (재확인)

- 단정적·간결. 마무리 요약 금지.
- 결과는 *파일 링크* 로만 제시. 잡설 없음.

---

*상속: `~/Desktop/2026/CLAUDE.md` 의 모든 규칙은 자동 적용된다. 이 파일은 그 위에 추가 제약만 얹는다.*
