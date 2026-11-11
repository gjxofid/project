"""Q&A 대화 저장 — 목록 · 불러오기 · 거절 답변은 맥락에서 뺀다."""
import database
import services.chat_service as cs


def test_saved_conversation_can_be_listed_and_reopened(test_db, monkeypatch):
    monkeypatch.setattr(cs, "SessionLocal", database.SessionLocal)
    sid = cs.start_session("quick_sort 코드 찾아줘 알려줘 정말 길게 물어보는 질문입니다 여기까지 자릅니다")
    cs.add_message(sid, "me", "quick_sort 코드 찾아줘")
    cs.add_message(sid, "ai", "quick_sort1 코드입니다", "출처 · 수업순서.pdf p.16")

    listed = cs.list_sessions()
    assert listed[0]["id"] == sid and len(listed[0]["title"]) <= 30
    msgs = cs.get_messages(sid)
    assert [m["role"] for m in msgs] == ["me", "ai"]
    assert msgs[1]["sources"] == "출처 · 수업순서.pdf p.16"


def test_title_is_short_summary_of_first_question():
    assert cs.make_title("어떤 파일에 있는 내용을 말해줘") == "어떤 파일 내용 정리"
    assert cs.make_title("  pivot 코드 찾아줘?  ") == "pivot 코드 찾기"


def test_deleted_session_disappears_with_its_messages(test_db, monkeypatch):
    monkeypatch.setattr(cs, "SessionLocal", database.SessionLocal)
    sid = cs.start_session("삭제할 대화")
    cs.add_message(sid, "me", "질문")
    cs.delete_session(sid)
    assert all(s["id"] != sid for s in cs.list_sessions())
    assert cs.get_messages(sid) == []


def test_history_pairs_skip_refusals():
    msgs = [
        {"role": "me", "text": "pivot 코드", "sources": None},
        {"role": "ai", "text": "제공된 문서에서 해당 내용을 찾을 수 없습니다.", "sources": None},
        {"role": "me", "text": "quick_sort1 설명", "sources": None},
        {"role": "ai", "text": "quick_sort1은 피벗 기준으로 나눕니다.", "sources": "출처 · a.pdf p.1"},
    ]
    assert cs.history_pairs(msgs) == [("quick_sort1 설명", "quick_sort1은 피벗 기준으로 나눕니다.")]
