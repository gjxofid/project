"""PLAN_15 M1 — 메일 쓰기 도우미 단위 테스트 (stdlib only)."""
from __future__ import annotations

import zipfile
from datetime import datetime
from urllib.parse import unquote

import pytest

from core import mail_composer as mc
from schemas import DocumentSchema
from services import mail_service as ms


QUOTE = {"item": "홈페이지 리뉴얼", "amount": "3,500,000원", "due": "11월 2일"}


# ── 조사 · 호칭 ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("word,kind,expected", [
    ("견적서", "을", "를"), ("자료", "을", "를"), ("데이터", "을", "를"), ("결과물", "을", "을"),
    ("오후 3시", "으로", "로"), ("4일", "으로", "로"), ("11월 4일 오후 4시", "으로", "로"),
    ("내일", "으로", "로"), ("다음 주 월요일", "으로", "로"), ("공학관", "으로", "으로"),
    ("ABC", "을", "을(를)"), ("", "으로", "(으)로"),
])
def test_josa(word, kind, expected):
    assert mc.josa(word, kind) == expected


def test_honorific():
    assert mc.honorific("홍길동") == "홍길동님"
    assert mc.honorific("김지도 교수님") == "김지도 교수님"
    assert mc.honorific("") == "담당자님"


# ── 초안 ─────────────────────────────────────────────────────────────────────

def test_every_situation_and_tone_builds():
    for key, sit in mc.SITUATIONS.items():
        values = {f.key: f"값{i}" for i, f in enumerate(sit.fields)}
        for tone in mc.TONES:
            d = mc.build_draft(key, values, tone, "홍길동", "허태량")
            assert d.subject and d.body
            assert "〈" not in d.subject + d.body, (key, tone)


def test_quote_polite_draft():
    d = mc.build_draft("quote", QUOTE, "정중하게", "김지도 교수님", "허태량")
    assert d.subject == "[견적서] 홈페이지 리뉴얼 견적 송부드립니다"
    assert d.body.startswith("안녕하세요, 김지도 교수님.\n허태량입니다.")
    assert "견적 금액은 3,500,000원입니다." in d.body
    assert "11월 2일까지 회신 부탁드립니다." in d.body
    assert d.body.rstrip().endswith("허태량 드림")


def test_concise_drops_optional_lines():
    polite = mc.build_draft("quote", QUOTE, "정중하게", "홍길동", "나")
    concise = mc.build_draft("quote", QUOTE, "간결하게", "홍길동", "나")
    assert "언제든 말씀해 주세요" in polite.body
    assert "언제든 말씀해 주세요" not in concise.body
    assert len(concise.body) < len(polite.body)


def test_friendly_uses_haeyo():
    d = mc.build_draft("quote", QUOTE, "친근하게", "홍길동", "태량")
    assert "보내 드려요" in d.body and "부탁드려요" in d.body
    assert "태량이에요" in d.body
    assert "드립니다" not in d.body


def test_firm_rewrites_requests():
    d = mc.build_draft("quote", QUOTE, "단호하게", "홍길동", "나")
    assert "회신 바랍니다" in d.body and "회신 부탁드립니다" not in d.body


def test_empty_fields_become_placeholders():
    d = mc.build_draft("quote", {"item": "로고"}, "정중하게", "홍길동", "")
    assert "〈금액〉" in d.body and "〈회신 기한〉" in d.body and "〈보내는 사람〉" in d.body


def test_optional_field_line_dropped_when_empty():
    base = {"what": "발송 지연", "action": "오늘 다시 보내겠습니다."}
    assert "경위" not in mc.build_draft("apology", base).body
    assert "경위를 말씀드리면, 주소 오기입" in mc.build_draft("apology", {**base, "reason": "주소 오기입"}).body


def test_reschedule_josa():
    d = mc.build_draft("reschedule", {"event": "팀 회의", "before": "3일 2시", "after": "4일 4시"})
    assert "3일 2시에서 4일 4시로 변경" in d.body


def test_request_josa():
    d = mc.build_draft("request", {"material": "실험 데이터", "purpose": "성능 비교"})
    assert "성능 비교에 필요한 실험 데이터를 요청" in d.body
    assert "까지 보내 주시면" not in d.body     # 기한(선택) 비면 문장 생략


# ── AI 응답 파싱 ─────────────────────────────────────────────────────────────

def test_prompt_contains_draft_and_rules():
    d = mc.build_draft("quote", QUOTE)
    p = mc.build_ai_prompt(d, "친근하게")
    assert "'친근하게'" in p and d.subject in p and "절대 바꾸지" in p


def test_parse_ok():
    d = mc.build_draft("quote", QUOTE, recipient="홍길동", sender="나")
    raw = ("제목: [견적서] 홈페이지 리뉴얼 견적 보내드려요\n본문:\n홍길동님 안녕하세요!\n"
           "홈페이지 리뉴얼 견적은 3,500,000원이고 11월 2일까지 답 주시면 돼요.\n나 드림")
    new, reason = mc.parse_ai_output(raw, d)
    assert reason == "" and new.subject.endswith("보내드려요") and "3,500,000원" in new.body


def test_parse_rejects_changed_number():
    d = mc.build_draft("quote", QUOTE)
    raw = "제목: 견적\n본문:\n금액은 3,000,000원입니다. 11월 2일까지 부탁드립니다. 감사합니다."
    new, reason = mc.parse_ai_output(raw, d)
    assert new is None and "3,500,000" in reason


def test_parse_rejects_bad_format():
    new, reason = mc.parse_ai_output("그냥 아무 말", mc.build_draft("free", {"title": "t", "content": "c"}))
    assert new is None and "형식" in reason


def test_facts():
    assert mc.facts("a@b.com 으로 3,500원, 〈금액〉 11월 2일.") == ["a@b.com", "3,500", "〈금액〉", "11", "2"]


# ── 검수 ─────────────────────────────────────────────────────────────────────

def levels(issues):
    return [i.level for i in issues]


def test_check_clean_draft_has_no_errors():
    d = mc.build_draft("quote", QUOTE, recipient="홍길동", sender="나")
    issues = mc.check("hong@example.com", d.subject, d.body, ["견적서.xlsx"])
    assert mc.can_send(issues) and issues == []


@pytest.mark.parametrize("to,msg", [("", "주소가 없어요"), ("hong@", "형식")])
def test_check_recipient(to, msg):
    issues = mc.check(to, "제목", "본문입니다. " * 10, [])
    assert issues[0].level == "error" and msg in issues[0].message
    assert not mc.can_send(issues)


def test_check_empty_subject_and_body():
    issues = mc.check("a@b.com", " ", "", [])
    assert levels(issues) == ["error", "error"]


def test_check_missing_attachment():
    d = mc.build_draft("quote", QUOTE, recipient="홍", sender="나")
    issues = mc.check("a@b.com", d.subject, d.body, [])
    assert any("첨부" in i.message and i.level == "warning" for i in issues)


def test_check_placeholders():
    d = mc.build_draft("quote", {"item": "로고"}, recipient="홍", sender="나")
    issue = [i for i in mc.check("a@b.com", d.subject, d.body, ["x"]) if "채우지 않은" in i.message][0]
    assert "〈금액〉" in issue.message


def test_check_tone_mix():
    body = "안녕하세요, 홍길동님.\n자료를 보내 드립니다.\n이거 내일까지 꼭 봐줘.\n감사합니다."
    issues = mc.check("a@b.com", "제목", body, [])
    assert any("반말" in i.message for i in issues)


def test_check_polite_only_no_tone_warning():
    body = "안녕하세요, 홍길동님.\n자료를 보내 드립니다.\n확인 부탁드려요.\n감사합니다."
    assert not any("반말" in i.message for i in mc.check("a@b.com", "제목", body, []))


def test_check_length_hints():
    assert any("짧아요" in i.message for i in mc.check("a@b.com", "제목", "확인 부탁드립니다.", []))
    assert any("길어요" in i.message for i in mc.check("a@b.com", "제목", "가" * 2100, []))
    assert any("제목이 길어요" in i.message for i in mc.check("a@b.com", "가" * 70, "본문입니다. " * 10, []))


# ── mailto ───────────────────────────────────────────────────────────────────

def test_mailto_url():
    url = mc.mailto_url("hong@example.com", "견적 & 일정", "1줄\n2줄")
    assert url.startswith("mailto:hong@example.com?subject=")
    assert "&" not in url.split("subject=")[1].split("&body=")[0]
    assert unquote(url.split("&body=")[1]) == "1줄\r\n2줄"


# ── mail_service ─────────────────────────────────────────────────────────────

def _doc(i, name):
    return DocumentSchema(id=i, filename=name, stored_path=f"/x/{i}", file_type="PDF",
                          file_size=1, status="READY", created_at=datetime.now())


def test_suggest_documents(monkeypatch):
    docs = [_doc(1, "홈페이지_리뉴얼_기획서.pdf"), _doc(2, "운영체제_정리.pdf"),
            _doc(3, "리뉴얼_견적_참고.docx")]
    monkeypatch.setattr(ms, "get_all_documents", lambda: docs)
    got = ms.suggest_documents("홈페이지 리뉴얼 견적 요청")
    assert [d.id for d in got] == [1, 3]


def test_suggest_documents_no_words(monkeypatch):
    monkeypatch.setattr(ms, "get_all_documents", lambda: [_doc(1, "a.pdf")])
    assert ms.suggest_documents("관련 요청 확인") == []


def test_create_quote_file(tmp_path):
    p = ms.create_quote_file("ABC상사", "로고 디자인", "1,200,000원", "11월 2일", tmp_path)
    assert p.name == "견적서_ABC상사.xlsx"
    with zipfile.ZipFile(p) as zf:
        sheet = zf.read("xl/worksheets/sheet1.xml").decode()
    assert "로고 디자인" in sheet and "1,200,000원" in sheet
    p2 = ms.create_quote_file("ABC상사", "x", "1", "y", tmp_path)
    assert p2.name == "견적서_ABC상사_2.xlsx"


def test_friendly_ieyo_follows_batchim():
    d = mc.build_draft("reschedule", {"event": "회의", "before": "1일", "after": "2일",
                                      "reason": "강의실 대관 문제"}, "친근하게")
    assert "문제예요." in d.body
    assert "원이에요." in mc.build_draft("quote", QUOTE, "친근하게").body


def test_create_quote_file_twice_with_unsafe_client_name(tmp_path):
    p1 = ms.create_quote_file("A/B상사", "x", "1", "y", tmp_path)
    p2 = ms.create_quote_file("A/B상사", "x", "1", "y", tmp_path)
    assert (p1.name, p2.name) == ("견적서_AB상사.xlsx", "견적서_AB상사_2.xlsx")


def test_create_quote_file_keeps_quotes_and_commas(tmp_path):
    p = ms.create_quote_file("홍길동", '"프리미엄" 패키지, 1년', "1,000원", "y", tmp_path)
    with zipfile.ZipFile(p) as zf:
        sheet = zf.read("xl/worksheets/sheet1.xml").decode()
    assert "&quot;프리미엄&quot; 패키지, 1년" in sheet


def test_export_document_same_size_new_content(tmp_path):
    src = tmp_path / "uuid.pdf"
    src.write_bytes(b"AAAA")
    doc = _doc(1, "보고서.pdf")
    doc.stored_path = str(src)
    out = tmp_path / "out"
    ms.export_document(doc, out)
    src.write_bytes(b"BBBB")                              # 크기는 같고 내용만 바뀜
    assert ms.export_document(doc, out).read_bytes() == b"BBBB"


def test_export_document(tmp_path):
    src = tmp_path / "uuid-1234.pdf"
    src.write_bytes(b"%PDF-1.4 test")
    doc = _doc(1, "운영체제_정리.pdf")
    doc.stored_path = str(src)
    out = tmp_path / "out"
    p1 = ms.export_document(doc, out)
    assert p1.name == "운영체제_정리.pdf" and p1.read_bytes() == b"%PDF-1.4 test"
    assert ms.export_document(doc, out) == p1            # 같은 파일이면 재사용
    src.write_bytes(b"%PDF-1.4 changed!!")
    assert ms.export_document(doc, out).name == "운영체제_정리_2.pdf"
