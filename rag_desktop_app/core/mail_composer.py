"""PLAN_15 M1 — 메일 쓰기 도우미 (Qt 비의존, 외부 의존 0).

상황 템플릿 + 입력칸 + 말투 → 제목·본문 초안.
로컬 AI 다듬기용 프롬프트 생성·응답 파싱(사실 검증 포함), 보내기 전 검수, mailto URL.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote


# ── 데이터 ───────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Field:
    key: str
    label: str
    placeholder: str = ""
    optional: bool = False


@dataclass(frozen=True)
class Situation:
    key: str
    label: str
    fields: Tuple[Field, ...]
    subject: str
    # (문장, 생략 가능) — 생략 가능 문장은 '간결하게'·'단호하게' 에서 빠진다.
    # {키} 는 입력값, {키:을} 처럼 쓰면 받침에 맞는 조사를 붙인다.
    # 문장에 쓰인 선택 입력칸이 비어 있으면 그 문장은 통째로 빠진다.
    lines: Tuple[Tuple[str, bool], ...]


SITUATIONS: Dict[str, Situation] = {s.key: s for s in [
    Situation(
        "quote", "견적서 보내기",
        (Field("item", "품목", "예: 홈페이지 리뉴얼"),
         Field("amount", "금액", "예: 3,500,000원 (VAT 별도)"),
         Field("due", "회신 기한", "예: 11월 2일(금)")),
        "[견적서] {item} 견적 송부드립니다",
        (("요청하신 {item} 견적서를 첨부와 같이 보내 드립니다.", False),
         ("견적 금액은 {amount}입니다.", False),
         ("검토하시고 {due}까지 회신 부탁드립니다.", False),
         ("궁금하신 점이 있으시면 언제든 말씀해 주세요.", True)),
    ),
    Situation(
        "meeting", "미팅 요청",
        (Field("topic", "주제", "예: 졸업작품 중간 점검"),
         Field("when", "희망 일시", "예: 11월 5일(화) 오후 3시"),
         Field("where", "장소 · 방식", "예: 공학관 302호 / Zoom")),
        "[미팅 요청] {topic} 관련 일정 문의",
        (("{topic} 관련하여 미팅을 요청드리고자 연락드립니다.", False),
         ("{when}에 {where}에서 뵐 수 있을지 여쭙습니다.", False),
         ("어려우시면 편하신 시간을 알려 주시면 맞추겠습니다.", True)),
    ),
    Situation(
        "apology", "사과",
        (Field("what", "어떤 일", "예: 자료 발송 지연"),
         Field("reason", "경위 (선택)", "예: 발송 주소를 잘못 입력했습니다.", optional=True),
         Field("action", "앞으로의 조치", "예: 오늘 중으로 다시 보내 드리겠습니다.")),
        "{what} 관련 사과드립니다",
        (("{what} 관련하여 불편을 드려 진심으로 사과드립니다.", False),
         ("경위를 말씀드리면, {reason}", False),
         ("{action}", False),
         ("다시 한번 양해 부탁드립니다.", True)),
    ),
    Situation(
        "reschedule", "일정 변경 알림",
        (Field("event", "일정", "예: 팀 회의"),
         Field("before", "기존 일시", "예: 11월 3일 오후 2시"),
         Field("after", "변경 일시", "예: 11월 4일 오후 4시"),
         Field("reason", "사유 (선택)", "예: 강의실 대관 문제", optional=True)),
        "[일정 변경] {event} 일정 안내",
        (("{event} 일정이 {before}에서 {after}{after:으로} 변경되었음을 알려 드립니다.", False),
         ("변경 사유는 {reason}입니다.", False),
         ("갑작스러운 변경으로 혼선을 드려 죄송합니다.", True)),
    ),
    Situation(
        "request", "자료 요청",
        (Field("material", "필요한 자료", "예: 지난 학기 실험 데이터"),
         Field("purpose", "용도", "예: 졸업작품 성능 비교"),
         Field("due", "기한 (선택)", "예: 이번 주 금요일", optional=True)),
        "[자료 요청] {material} 요청드립니다",
        (("{purpose}에 필요한 {material}{material:을} 요청드리고자 연락드립니다.", False),
         ("가능하시다면 {due}까지 보내 주시면 감사하겠습니다.", False),
         ("바쁘신 와중에 번거롭게 해 드려 죄송합니다.", True)),
    ),
    Situation(
        "free", "자유 작성",
        (Field("title", "제목", "메일 제목"),
         Field("content", "전달할 내용", "하고 싶은 말을 적어 주세요")),
        "{title}",
        (("{content}", False),),
    ),
]}

TONES = ["정중하게", "간결하게", "친근하게", "단호하게"]

# 친근하게: 합쇼체 → 해요체 (템플릿에 쓰인 어미만)
_FRIENDLY = [
    ("진심으로 사과드립니다", "정말 죄송해요"), ("사과드립니다", "사과드려요"),
    ("부탁드립니다", "부탁드려요"), ("드립니다", "드려요"),
    ("여쭙습니다", "여쭤봐요"), ("맞추겠습니다", "맞출게요"), ("감사하겠습니다", "감사하겠어요"),
    ("죄송합니다", "죄송해요"),
]
# '입니다.' → 받침 있으면 '이에요.', 없으면 '예요.' (문제예요 / 3,500,000원이에요)
_IMNIDA = re.compile(r"(\S)입니다\.")
# 단호하게: 요청을 분명하게
_FIRM = [
    ("회신 부탁드립니다", "회신 바랍니다"), ("보내 주시면 감사하겠습니다", "보내 주시기 바랍니다"),
    ("양해 부탁드립니다", "양해 바랍니다"),
]


# ── 문자열 도우미 ─────────────────────────────────────────────────────────────

def _has_batchim(word: str) -> Optional[bool]:
    """마지막 글자 받침 여부. 한글이 아니면 숫자 읽기로 판단, 그래도 모르면 None."""
    word = word.strip()
    if not word:
        return None
    ch = word[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    if ch.isdigit():
        return ch in "013678"   # 영, 일, 삼, 육, 칠, 팔
    return None


def josa(word: str, kind: str) -> str:
    """조사 선택: kind = 을 / 이 / 은 / 와 / 으로."""
    pairs = {"을": ("을", "를"), "이": ("이", "가"), "은": ("은", "는"), "와": ("과", "와")}
    b = _has_batchim(word)
    if kind == "으로":
        ch = word.strip()[-1:] if word.strip() else ""
        rieul = "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 == 8
        if b is None:
            return "(으)로"
        return "로" if (not b or rieul) else "으로"
    with_b, without_b = pairs[kind]
    if b is None:
        return f"{with_b}({without_b})"
    return with_b if b else without_b


def honorific(name: str) -> str:
    """'김지도 교수님' 처럼 이미 '님'이 있으면 그대로, 없으면 '님' 붙이기."""
    name = name.strip()
    if not name:
        return "담당자님"
    return name if name.endswith("님") else f"{name}님"


_TOKEN = re.compile(r"\{(\w+)(?::(\w+))?\}")


def _render(text: str, values: Dict[str, str], labels: Dict[str, str]) -> str:
    def sub(m):
        key, j = m.group(1), m.group(2)
        val = values.get(key, "").strip()
        if j:
            return josa(val, j) if val else ""
        return val or f"〈{labels.get(key, key)}〉"
    return _TOKEN.sub(sub, text)


# ── 초안 ─────────────────────────────────────────────────────────────────────

@dataclass
class Draft:
    subject: str
    body: str


def build_draft(situation_key: str, values: Dict[str, str], tone: str = "정중하게",
                recipient: str = "", sender: str = "") -> Draft:
    """템플릿 초안. 빈 입력칸은 〈라벨〉 자리표시로 남는다 (검수에서 경고)."""
    sit = SITUATIONS[situation_key]
    labels = {f.key: f.label.split(" (")[0] for f in sit.fields}
    optional_keys = {f.key for f in sit.fields if f.optional}
    to = honorific(recipient)
    me = sender.strip() or "〈보내는 사람〉"

    core: List[str] = []
    for text, droppable in sit.lines:
        if droppable and tone in ("간결하게", "단호하게"):
            continue
        used = {m.group(1) for m in _TOKEN.finditer(text)}
        if used & optional_keys and not any(values.get(k, "").strip() for k in used & optional_keys):
            continue
        core.append(_render(text, values, labels))

    if tone == "친근하게":
        swapped = []
        for line in core:
            for a, b in _FRIENDLY:
                line = line.replace(a, b)
            line = _IMNIDA.sub(
                lambda m: m[1] + ("예요." if _has_batchim(m[1]) is False else "이에요."), line)
            swapped.append(line)
        core = swapped
    elif tone == "단호하게":
        swapped = []
        for line in core:
            for a, b in _FIRM:
                line = line.replace(a, b)
            swapped.append(line)
        core = swapped

    if tone == "정중하게":
        head = [f"안녕하세요, {to}.", f"{me}입니다.", "", "항상 도움 주셔서 감사합니다."]
        tail = ["감사합니다.", f"{me} 드림"]
    elif tone == "간결하게":
        head = [f"{to}, 안녕하세요. {me}입니다."]
        tail = ["감사합니다.", me]
    elif tone == "친근하게":
        head = [f"{to}, 안녕하세요! {me}{'이에요' if _has_batchim(me) else '예요'}."]
        tail = ["좋은 하루 보내세요!", f"{me} 드림"]
    else:   # 단호하게
        head = [f"{to}께,", f"{me}입니다."]
        tail = ["확인 부탁드립니다.", me]

    body = "\n".join(head + [""] + core + [""] + tail)
    return Draft(_render(sit.subject, values, labels), body)


# ── 로컬 AI 다듬기 ───────────────────────────────────────────────────────────

def build_ai_prompt(draft: Draft, tone: str) -> str:
    return (
        "당신은 한국어 비즈니스 메일 교정 도우미입니다.\n"
        f"아래 메일 초안을 '{tone}' 말투로 자연스럽게 다듬으세요.\n"
        "규칙:\n"
        "1. 이름, 날짜, 시간, 금액, 숫자, 메일 주소는 절대 바꾸지 마세요.\n"
        "2. 〈꺾쇠〉 자리표시는 그대로 두세요.\n"
        "3. 없는 내용을 지어내지 마세요.\n"
        "4. 반드시 아래 형식으로만 출력하세요.\n"
        "제목: (한 줄)\n"
        "본문:\n"
        "(여러 줄)\n\n"
        "[초안]\n"
        f"제목: {draft.subject}\n"
        f"본문:\n{draft.body}\n"
    )


_FACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\d[\d,.:]*|〈[^〉]+〉")


def facts(text: str) -> List[str]:
    """바뀌면 안 되는 값: 메일 주소, 숫자, 〈자리표시〉."""
    return [m.group(0).rstrip(".,") for m in _FACT.finditer(text)]


def parse_ai_output(raw: str, original: Draft) -> Tuple[Optional[Draft], str]:
    """AI 응답 → Draft. 형식이 틀리거나 사실(숫자·주소·자리표시)이 빠지면 (None, 이유)."""
    m_subj = re.search(r"제목\s*[:：]\s*(.+)", raw)
    m_body = re.search(r"본문\s*[:：]\s*\n?([\s\S]+)", raw)
    if not m_subj or not m_body:
        return None, "AI 응답 형식을 알아볼 수 없어요"
    subject = m_subj.group(1).strip()
    body = m_body.group(1).strip()
    if not subject or len(body) < 10:
        return None, "AI 응답이 비어 있어요"
    out = subject + "\n" + body
    missing = [f for f in facts(original.subject + "\n" + original.body) if f not in out]
    if missing:
        return None, f"AI가 중요한 값을 바꿨어요 ({', '.join(dict.fromkeys(missing))}) — 원래 초안을 유지했어요"
    return Draft(subject, body), ""


# ── 보내기 전 검수 ───────────────────────────────────────────────────────────

@dataclass
class Issue:
    level: str      # error | warning | info
    message: str


_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ATTACH_WORDS = re.compile(r"첨부|attached|attachment", re.I)
_PLACEHOLDER = re.compile(r"〈[^〉\n]+〉")
_POLITE_END = re.compile(r"(요|니다|세요|까요|죠|오)[.!?~)]*$")
_CASUAL_END = re.compile(r"((?<!니)다|해|야|어|아|지|냐|라|자|게|래|네|줘|봐|와|니)[.!?~]*$")


def _sentences(body: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", body)
    return [p.strip() for p in parts if len(p.strip()) >= 4]


def check(to: str, subject: str, body: str, attachments: List[str]) -> List[Issue]:
    issues: List[Issue] = []
    to = (to or "").strip()
    if not to:
        issues.append(Issue("error", "받는 사람 메일 주소가 없어요"))
    elif not _EMAIL.match(to):
        issues.append(Issue("error", f"받는 사람 메일 주소 형식이 이상해요: {to}"))
    if not (subject or "").strip():
        issues.append(Issue("error", "제목이 비어 있어요"))
    if not (body or "").strip():
        issues.append(Issue("error", "본문이 비어 있어요"))
        return issues

    if _ATTACH_WORDS.search(body) and not attachments:
        issues.append(Issue("warning", "본문에 '첨부'라고 썼는데 첨부 파일이 없어요"))
    holes = list(dict.fromkeys(_PLACEHOLDER.findall(subject + "\n" + body)))
    if holes:
        issues.append(Issue("warning", f"채우지 않은 칸이 있어요: {', '.join(holes[:4])}"))

    polite = casual = None
    for s in _sentences(body):
        if _POLITE_END.search(s):
            polite = polite or s
        elif _CASUAL_END.search(s):
            casual = casual or s
    if polite and casual:
        issues.append(Issue("warning", f"존댓말과 반말이 섞여 있어요: \"{casual[:30]}\""))

    n = len(body.strip())
    if n < 40:
        issues.append(Issue("info", "본문이 너무 짧아요 — 용건이 잘 전달되는지 확인해 보세요"))
    elif n > 2000:
        issues.append(Issue("info", "본문이 길어요 — 핵심만 남기면 더 잘 읽혀요"))
    if len(subject.strip()) > 60:
        issues.append(Issue("info", "제목이 길어요 — 60자 이내를 권해요"))
    return issues


def can_send(issues: List[Issue]) -> bool:
    return not any(i.level == "error" for i in issues)


# ── 보내기 ───────────────────────────────────────────────────────────────────

def mailto_url(to: str, subject: str, body: str) -> str:
    """기본 메일 앱용 mailto URL (줄바꿈 CRLF)."""
    q = lambda s: quote(s, safe="")   # noqa: E731
    return (f"mailto:{quote(to.strip(), safe='@.+-_')}"
            f"?subject={q(subject)}&body={q(body.replace(chr(10), chr(13) + chr(10)))}")
