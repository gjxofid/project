# START HERE — SecondMind v1 (2026_2)

> 작성: 2026-05-21
> 이 폴더는 `~/Desktop/2026/rag_desktop_app/` 의 **계획서만** 가지고 깨끗하게 다시 시작하는 작업 폴더다.

---

## 1. 지금 어디까지 왔나

> 2026-10-26: 퀴즈 카드·카드 풀이·SM-2·알림·보안 볼트 **전부 삭제**. 새 파일 생성 + 주요 연락처 추가. (PLAN_09 개정)

| 주차 | 작업 | 상태 |
|---|---|---|
| W1 | Sealed Eval (PLAN_10) | ✅ |
| W2 | 새 파일 생성 — 45개 형식 (PLAN_13) | ✅ 코드/테스트 — 수동 확인 남음 |
| W3 | 주요 연락처 — 대시보드 오른쪽 (PLAN_14) | ✅ 코드/테스트 — 수동 확인 남음 |
| W4 | 메일 도우미 M1 — 템플릿 · 말투 · 로컬 AI · 첨부 추천 · 검수 (PLAN_15) | ✅ 코드/테스트 — 수동 확인 남음 |
| **W5** | **업무 상태 (M3) ✅ · 메일 계정 연결 (M2) · 통합 점검 · 데모** | **← 진행 중** |

`pytest -q` → **279/279 PASS**. 통합 점검(실제 모델 · 임시 데이터 폴더) 6/6 — 업로드 · 채팅 이어서 묻기 · 요약 · 회신 대기 · 재처리/삭제 · 전체 화면 이동.

> 2026-10-27: 전체 감사 버그 수정 · 카드 호버 효과 · Q&A 스트리밍 · 앱 시작 시 모델 미리 로드 ·
> LLM 을 Apple Silicon 에서 **MLX 8bit** 로 실행 (M1 실측 8.7 → 17 tok/s, 로딩 15s → 2s) · 새 앱 아이콘.
> 이후: 문서 다시 처리 · Q&A 메신저형 대화 + 이어서 묻기 · 오프라인 즉시 시작(로컬 캐시 우선) ·
> M3 업무 상태(대시보드 '회신 기다리는 메일') · 설정 안전장치. 골든셋 기준점 `eval/baseline_docusearch.json` 70%.
> 2026-10-28: 감사 #1~#8 (다중 업로드 크래시 · 설정 원자적 저장 · BM25 캐시 등) · PyMuPDF 레이아웃 제외(앱 1.4GB).

---

## 2. 이 폴더의 구조

```
2026_2/
├── START_HERE.md         ← 이 파일 (가장 먼저 읽기)
├── CLAUDE.md             ← 프로젝트 헌법
├── plans/
│   ├── PLAN_09_secondmind_v1.md   ← 로드맵
│   ├── PLAN_10_sealed_eval.md     ← W1 (회귀 안전망)
│   ├── PLAN_13_file_creator.md    ← W2 (새 파일 생성)
│   ├── PLAN_14_contacts.md        ← W3 (주요 연락처)
│   └── PLAN_15_mail.md            ← W4~ (메일 도우미)
└── rag_desktop_app/      ← 코드 / 테스트
```

**규칙**: 이 폴더에서 작업할 때, *계획서가 아닌* 파일은 코드/테스트/설정뿐이다.

---

## 3. "무엇을 클릭하면 프로그램이 실행되나"

- **설치된 앱:** 바탕화면 `SecondMind.app` 더블클릭
- **개발 실행:**

```bash
$ cd ~/Desktop/2026_2/rag_desktop_app
$ ~/.venvs/secondmind/bin/python -m gui.main
```

> 가상환경은 iCloud 밖 `~/.venvs/secondmind` (Desktop 안에 두면 iCloud 가 파일을 빼서 멈춤).
> 앱 재빌드: `build_app.command` 더블클릭 → 결과물 `~/.cache/secondmind-build/dist/`

→ PySide6 메인 윈도우가 뜨고 대시보드가 열림. 오른쪽에 "주요 연락처" 패널.
사이드바는 대시보드 · 문서(업로드·목록·카테고리·드라이브 탭) · AI 도구(검색·Q&A·요약 탭) · 설정 4개.
헤더 "＋ 새 파일" 버튼에서 PDF·Word·PowerPoint·Excel 등 새 파일 생성.

테스트만 돌리려면:

```bash
$ cd ~/Desktop/2026_2/rag_desktop_app
$ ~/.venvs/secondmind/bin/python -m pytest -q
```

---

## 4. 진행 순서 (Claude 가 따를 것)

1. `plans/` 의 해당 PLAN §체크리스트를 따른다.
2. 각 단계 끝나면 `pytest -q` 로 회귀 0건 확인.
3. 이 파일 §1 갱신.

---

## 5. 이전 폴더는 어떻게 하나

- 삭제 안 함. 참고용으로 그대로 둔다.
- 만약 이전 폴더의 코드가 필요하면 *명시적으로* 복사해온다. 자동 동기화 안 함.
- 이전 폴더의 W1/W2 테스트가 통과한다는 사실 자체가 *명세서 역할* — 새 폴더에서도 같은 테스트가 통과하면 동등.

---

## 6. 다음 한 발

1. 사용자 수동 확인: PLAN_13 T5, PLAN_14 T4, PLAN_15 T5 · T7(업무 상태) — 바탕화면 앱에서
2. W5 — M2 메일 계정 연결 (IMAP/SMTP · 키체인) — 실제 계정으로 사용자와 함께
3. 정리 후보 (사용자 확인 필요): 예전 float16 Qwen 캐시 2벌 11.6GB · 볼트 잔재 (`vault/` · `vault_config.json`)
   — PyMuPDF 레이아웃은 제외 완료, golden_v0 는 W1 형식 시드로 유지
   (출하 빌드 → `~/Desktop/SecondMind.app`)
4. 빌드 앱 데이터·로그: `~/Library/Application Support/SecondMind/` (`logs/` 에 모델 로딩·오류 기록)

---

*이 파일은 작업 진척에 따라 §1, §3 을 계속 갱신한다.*
