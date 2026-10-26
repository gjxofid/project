# 13 — 새 파일 생성 (W2)

> 작성: 2026-10-26
> 부모: PLAN_09 — N1

---

## 0. 한 줄 요약

헤더 "＋ 새 파일" 버튼 (또는 대시보드 빠른 실행) → 형식 선택 → 파일 이름 / 제목 / 내용 → [파일 만들기]. 45개 형식, 전부 stdlib 로 직접 작성 (외부 라이브러리 0).

---

## 1. 지원 형식 (45)

| 그룹 | 형식 | 내용 해석 |
|---|---|---|
| 문서 | pdf, docx, odt, rtf, html, md, txt, epub, tex | 한 줄 = 한 문단 |
| 표 | xlsx, ods, csv, tsv | 한 줄 = 한 행, 탭 또는 쉼표로 열 구분. 첫 행 굵게 |
| 슬라이드 | pptx, odp | 빈 줄로 슬라이드 구분, 블록 첫 줄 = 제목, 나머지 = 글머리. 제목 입력 시 표지 슬라이드 |
| 데이터 | json, xml, yaml, toml, ini, ipynb | 한 줄 = 한 항목. JSON 은 올바른 JSON 이면 그대로 |
| 코드 | py, js, ts, java, c, cpp, h, cs, go, rs, swift, kt, rb, php, dart, lua, r, pl, sh, sql, css | 제목 = 맨 위 주석, 내용 그대로 |
| 기타 | svg, ics, log | ics 는 내일 09:00~10:00 일정 |

미지원: `.hwp` / `.hwpx` (한글) — 바이너리/OWPML 규격이 커서 v1 제외. 필요 시 docx 로 만들어 한글에서 열기.

---

## 2. 구현 메모

- PDF: 비임베드 CID 폰트 (`HYGoThic-Medium`, Adobe-Korea1, `UniKS-UCS2-H`) — 한글 지원, 자동 줄바꿈·페이지 넘김.
- docx/xlsx/pptx: OOXML 최소 패키지 직접 작성. odt/ods/odp: ODF 1.2. epub: EPUB 3.
- 저장은 임시 파일 → rename (실패 시 반쪽 파일 없음). 같은 이름이 있으면 덮어쓰기 확인.

---

## 3. 파일

| 파일 | 역할 |
|---|---|
| `rag_desktop_app/core/file_creator.py` | 형식 레지스트리 + 생성 (Qt 비의존) |
| `rag_desktop_app/gui/file_creator_widget.py` | "새 파일" 화면 |
| `rag_desktop_app/gui/main_window.py` | 헤더 "새 파일" 버튼 → 새 파일 화면 |
| `rag_desktop_app/gui/dashboard_widget.py` | 빠른 실행 "＋ 새 파일" 버튼 |
| `rag_desktop_app/tests/test_file_creator.py` | stdlib 파서로 구조 검증 |

---

## 4. 체크리스트

- [x] T1 — `core/file_creator.py` 45개 형식
- [x] T2 — `tests/test_file_creator.py` PASS
- [x] T3 — 외부 검증: python-docx / python-pptx / openpyxl / pypdf 로 열림, macOS Quick Look 렌더링 (pdf·docx·pptx·xlsx 한글 정상)
- [x] T4 — GUI 화면 + 헤더 버튼 + 대시보드 버튼 (오프스크린 캡처 확인)
- [ ] T5 — 사용자 환경: `python -m gui.main` → 새 파일 → pdf/docx/pptx/xlsx 각 1개 만들고 "열기"

---

*상태: 코드 완료. T5 수동 확인 남음.*
