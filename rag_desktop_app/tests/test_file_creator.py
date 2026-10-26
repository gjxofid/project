"""PLAN_13 — 새 파일 생성 단위 테스트 (stdlib only).

각 형식이 *열 수 있는 구조* 인지 stdlib 파서로 확인한다.
(실제 앱 렌더링은 PLAN_13 §5 수동 체크)
"""
from __future__ import annotations

import csv
import json
import tomllib
import zipfile
from xml.dom import minidom

import pytest

from core import file_creator as fc


TITLE = "보고서 & <요약>"
BODY = "첫 문단입니다.\n\n둘째 문단: 특수문자 & < > \" ' \\ { } % $ # _"


def make(tmp_path, ext, body=BODY, title=TITLE, name="샘플"):
    return fc.create_file(tmp_path, name, ext, title, body)


# ── 레지스트리 ────────────────────────────────────────────────────────────────

def test_every_format_has_writer():
    assert set(fc.FORMATS) <= set(fc._WRITERS)


def test_major_formats_present():
    for ext in ["pdf", "docx", "pptx", "xlsx", "odt", "ods", "odp", "rtf",
                "html", "md", "txt", "csv", "json", "epub", "py"]:
        assert ext in fc.FORMATS


def test_groups_cover_all_formats():
    flat = [f.ext for _, fmts in fc.formats_by_group() for f in fmts]
    assert sorted(flat) == sorted(fc.FORMATS)
    assert all(g in fc.CONTENT_HINTS for g, _ in fc.formats_by_group())


@pytest.mark.parametrize("ext", sorted(fc.FORMATS))
def test_every_format_creates_nonempty_file(tmp_path, ext):
    path = make(tmp_path, ext)
    assert path.name == f"샘플.{ext}"
    assert path.stat().st_size > 0
    assert not list(tmp_path.glob(".*.tmp"))       # 임시 파일 남지 않음


@pytest.mark.parametrize("ext", sorted(fc.FORMATS))
def test_every_format_accepts_empty_input(tmp_path, ext):
    assert fc.create_file(tmp_path, "", ext).name == f"새 파일.{ext}"


# ── 파일 이름 / 예외 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("name,ext,expected", [
    ("보고서", "pdf", "보고서.pdf"),
    ("보고서.pdf", "pdf", "보고서.pdf"),
    ("보고서.PDF", ".pdf", "보고서.pdf"),
    ('a/b:c*?"<>|', "txt", "abc.txt"),
    ("  ", "docx", "새 파일.docx"),
    ("...", "md", "새 파일.md"),
])
def test_safe_filename(name, ext, expected):
    assert fc.safe_filename(name, ext) == expected


def test_unknown_format_raises(tmp_path):
    with pytest.raises(ValueError, match="지원하지 않는"):
        fc.create_file(tmp_path, "x", "exe")


def test_existing_file_not_overwritten(tmp_path):
    p = make(tmp_path, "txt", body="원본")
    with pytest.raises(FileExistsError):
        make(tmp_path, "txt", body="새 내용")
    assert "원본" in p.read_text(encoding="utf-8")


def test_overwrite_flag(tmp_path):
    make(tmp_path, "txt", body="원본")
    p = fc.create_file(tmp_path, "샘플", "txt", TITLE, "새 내용", overwrite=True)
    assert "새 내용" in p.read_text(encoding="utf-8")


def test_creates_missing_directory(tmp_path):
    assert make(tmp_path / "a" / "b", "md").exists()


# ── 내용 해석 ─────────────────────────────────────────────────────────────────

def test_parse_rows_comma_and_tab():
    assert fc.parse_rows('a,b\n"c,d",e\n\nx\ty z') == [["a", "b"], ["c,d", "e"], ["x", "y z"]]


def test_parse_slides():
    slides = fc.parse_slides("표지", "개요\n- 하나\n• 둘\n\n\n결론")
    assert slides == [("표지", []), ("개요", ["하나", "둘"]), ("결론", [])]


def test_parse_slides_empty():
    assert fc.parse_slides("", "") == [("", [])]


# ── 형식별 구조 검증 ──────────────────────────────────────────────────────────

def _zip_xml_ok(path):
    with zipfile.ZipFile(path) as zf:
        assert zf.testzip() is None
        for name in zf.namelist():
            if name.endswith((".xml", ".rels", ".opf", ".xhtml")):
                minidom.parseString(zf.read(name))
        return zf.namelist(), zf


@pytest.mark.parametrize("ext", ["docx", "xlsx", "pptx"])
def test_ooxml_package(tmp_path, ext):
    names, _ = _zip_xml_ok(make(tmp_path, ext))
    assert "[Content_Types].xml" in names and "_rels/.rels" in names


def test_docx_contains_text(tmp_path):
    with zipfile.ZipFile(make(tmp_path, "docx")) as zf:
        xml = zf.read("word/document.xml").decode()
    assert "보고서 &amp; &lt;요약&gt;" in xml and "첫 문단입니다." in xml


def test_xlsx_cells(tmp_path):
    p = make(tmp_path, "xlsx", body="이름,점수\n철수,95\n영희,010")
    with zipfile.ZipFile(p) as zf:
        sheet = zf.read("xl/worksheets/sheet1.xml").decode()
        wb = zf.read("xl/workbook.xml").decode()
    assert '<c r="B2"><v>95</v></c>' in sheet            # 숫자 셀
    assert "<t xml:space=\"preserve\">010</t>" in sheet    # 앞자리 0 은 문자열
    assert 's="1"' in sheet                               # 머리글 굵게
    assert 'name="보고서 &amp; &lt;요약&gt;"' in wb


def test_xlsx_sheet_name_sanitized():
    assert fc._sheet_name("a/b[c]:d*e?f\\g" * 5) == ("abcdefg" * 5)[:31]
    assert fc._sheet_name("") == "Sheet1"


def test_col_name():
    assert [fc._col_name(i) for i in (0, 25, 26, 27, 701, 702)] == ["A", "Z", "AA", "AB", "ZZ", "AAA"]


def test_pptx_slide_count(tmp_path):
    p = make(tmp_path, "pptx", body="개요\n- 하나\n\n결론\n- 둘")
    names, _ = _zip_xml_ok(p)
    assert sorted(n for n in names if n.startswith("ppt/slides/slide")) == [
        "ppt/slides/slide1.xml", "ppt/slides/slide2.xml", "ppt/slides/slide3.xml"]


@pytest.mark.parametrize("ext,mime", [
    ("odt", "application/vnd.oasis.opendocument.text"),
    ("ods", "application/vnd.oasis.opendocument.spreadsheet"),
    ("odp", "application/vnd.oasis.opendocument.presentation"),
    ("epub", "application/epub+zip"),
])
def test_odf_epub_mimetype_first_and_stored(tmp_path, ext, mime):
    p = make(tmp_path, ext)
    _zip_xml_ok(p)
    with zipfile.ZipFile(p) as zf:
        first = zf.infolist()[0]
        assert first.filename == "mimetype"
        assert first.compress_type == zipfile.ZIP_STORED
        assert zf.read("mimetype").decode() == mime


def test_pdf_structure(tmp_path):
    data = make(tmp_path, "pdf").read_bytes()
    assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
    assert b"/UniKS-UCS2-H" in data
    # xref 오프셋이 실제 객체 위치와 일치하는지
    xref_at = int(data.rsplit(b"startxref", 1)[1].split()[0])
    lines = data[xref_at:].split(b"\n")
    count = int(lines[1].split()[1])
    for oid in range(1, count):
        off = int(lines[2 + oid].split()[0])
        assert data[off:].startswith(f"{oid} 0 obj".encode())


def test_pdf_multi_page(tmp_path):
    data = make(tmp_path, "pdf", body="\n".join(f"{i}번째 줄" for i in range(200))).read_bytes()
    assert data.count(b"/Type /Page ") >= 3


def test_pdf_wrap_respects_width():
    for line in fc._wrap("가나다라마바사아자차카타파하" * 10, 11, 200):
        assert sum(fc._char_w(c) for c in line) * 11 <= 200


def test_pdf_wrap_breaks_on_space():
    assert fc._wrap("hello world foo", 10, 50) == ["hello", "world foo"]   # 단어 중간 → 앞 공백에서
    assert fc._wrap("hello world foo", 10, 60) == ["hello world", "foo"]   # 끝 공백 제거


def test_text_formats(tmp_path):
    assert make(tmp_path, "md").read_text(encoding="utf-8").startswith("# 보고서")
    assert "<h1>보고서 &amp; &lt;요약&gt;</h1>" in make(tmp_path, "html").read_text(encoding="utf-8")
    minidom.parse(str(make(tmp_path, "svg")))
    minidom.parse(str(make(tmp_path, "xml")))


def test_json_wraps_plain_text(tmp_path):
    data = json.loads(make(tmp_path, "json").read_text(encoding="utf-8"))
    assert data == {"title": TITLE, "content": ["첫 문단입니다.", BODY.splitlines()[2]]}


def test_json_keeps_valid_json_body(tmp_path):
    p = make(tmp_path, "json", body='{"a": [1, 2]}')
    assert json.loads(p.read_text(encoding="utf-8")) == {"a": [1, 2]}


def test_toml_parses(tmp_path):
    data = tomllib.loads(make(tmp_path, "toml").read_text(encoding="utf-8"))
    assert data["title"] == TITLE and len(data["content"]) == 2


def test_csv_round_trip_with_bom(tmp_path):
    p = make(tmp_path, "csv", body='이름,메모\n철수,"쉼표, 포함"')
    with open(p, encoding="utf-8-sig", newline="") as f:
        assert list(csv.reader(f)) == [["이름", "메모"], ["철수", "쉼표, 포함"]]


def test_tsv_uses_tabs(tmp_path):
    assert "a\tb" in make(tmp_path, "tsv", body="a,b").read_text(encoding="utf-8-sig")


def test_ipynb_valid(tmp_path):
    nb = json.loads(make(tmp_path, "ipynb", body="print('hi')").read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4 and nb["cells"][1]["source"] == ["print('hi')"]


def test_rtf_is_ascii_with_unicode_escapes(tmp_path):
    text = make(tmp_path, "rtf", body="한 😀").read_text(encoding="ascii")
    assert text.startswith("{\\rtf1") and "\\u-10916?" in text  # '한' = U+D55C → 16비트 부호 있는 값
    assert "\\u-10179?\\u-8704?" in text                         # 😀 서로게이트 쌍


@pytest.mark.parametrize("ext,prefix", [
    ("py", "#!/usr/bin/env python3\n# 보고서"),
    ("js", "// 보고서"),
    ("sql", "-- 보고서"),
    ("css", "/* 보고서"),
    ("php", "<?php\n// 보고서"),
])
def test_code_header(tmp_path, ext, prefix):
    assert make(tmp_path, ext, body="x = 1").read_text(encoding="utf-8").startswith(prefix)


def test_python_file_compiles(tmp_path):
    p = make(tmp_path, "py", body="def f():\n    return 1\n")
    compile(p.read_text(encoding="utf-8"), str(p), "exec")


def test_ics_fields(tmp_path):
    text = make(tmp_path, "ics", body="회의, 준비; 자료").read_bytes().decode("utf-8")
    assert "BEGIN:VEVENT" in text and "SUMMARY:보고서 & <요약>" in text
    assert "DESCRIPTION:회의\\, 준비\\; 자료" in text and "\r\n" in text
