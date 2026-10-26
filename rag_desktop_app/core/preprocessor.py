import re
import unicodedata


class Preprocessor:

    def clean(self, text: str) -> str:
        # 유니코드 정규화 (NFC) — 한국어 자모 분리 방지
        text = unicodedata.normalize("NFC", text)

        # PDF 하이픈 줄바꿈 복원 ("단어-\n단어" → "단어단어")
        text = re.sub(r"-\n([가-힣a-zA-Z])", r"\1", text)

        # 제어문자 제거 (개행·탭 제외)
        text = re.sub(r"[^\S\n\t ]+", " ", text)

        # 연속 공백 정리
        text = re.sub(r"[ \t]+", " ", text)

        # 3개 이상의 연속 줄바꿈 → 2개로
        text = re.sub(r"\n{3,}", "\n\n", text)

        # 특수문자 처리 — 한글·영문·숫자·기본 문장부호·수식·단위 유지
        # 제거 대상: 일반 기호를 제외한 장식용 특수문자 (예: ★, ☎ 등)
        text = re.sub(
            r"[^\uAC00-\uD7A3\u3130-\u318F"  # 한글 음절·자모
            r"a-zA-Z0-9"
            r"\s"
            r"\.\,\!\?\(\)\[\]\{\}\:\;\'\"\-\_"
            r"\%\/\+\=\<\>\*\&\@\#"
            r"\·\·\※\→\←\↑\↓\°\′\″"
            r"\u2013\u2014"          # em/en dash
            r"]+",
            " ",
            text,
        )

        return text.strip()
