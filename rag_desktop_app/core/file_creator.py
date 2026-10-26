"""PLAN_13 — 새 파일 생성 (외부 의존 0, Qt 비의존).

제목(title) + 내용(body) 두 입력만으로 여러 형식의 파일을 만든다.
모든 형식은 stdlib (zipfile / xml escape / 직접 작성한 PDF) 만으로 생성 → 오프라인 동작.

내용 해석 규칙:
  - 문서류 (docx/odt/pdf/rtf/html/md/txt/epub/tex/svg) : 한 줄 = 한 문단
  - 표 (xlsx/ods/csv/tsv)                              : 한 줄 = 한 행, 탭 또는 쉼표로 열 구분
  - 슬라이드 (pptx/odp)                                 : 빈 줄로 슬라이드 구분, 블록 첫 줄 = 슬라이드 제목
  - 코드                                                : 제목은 주석 헤더, 내용은 그대로
"""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape


@dataclass(frozen=True)
class FileFormat:
    ext: str        # 점 없는 확장자 (예: "pdf")
    label: str      # 사용자 표시명
    group: str      # 문서 / 표 / 슬라이드 / 데이터 / 코드 / 기타


GROUP_ORDER = ["문서", "표", "슬라이드", "데이터", "코드", "기타"]

CONTENT_HINTS = {
    "문서":   "한 줄이 한 문단이 됩니다.",
    "표":     "한 줄이 한 행입니다. 열은 탭 또는 쉼표로 구분하세요. 첫 행은 머리글로 굵게 표시됩니다.",
    "슬라이드": "빈 줄로 슬라이드를 나눕니다. 각 블록의 첫 줄은 슬라이드 제목, 나머지 줄은 글머리 항목입니다.",
    "데이터": "한 줄이 한 항목이 됩니다. 내용이 올바른 JSON 이면 그대로 사용합니다.",
    "코드":   "제목은 맨 위 주석으로 들어가고, 내용은 그대로 저장됩니다.",
    "기타":   "한 줄이 한 문단(또는 설명 한 줄)이 됩니다.",
}


# ── 공통 유틸 ─────────────────────────────────────────────────────────────────

def _x(text: str) -> str:
    """XML 텍스트 이스케이프 (+ XML 1.0 금지 제어문자 제거)."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return _xml_escape(text, {'"': "&quot;"})


def _lines(body: str) -> List[str]:
    """비어 있지 않은 줄 목록."""
    return [ln.rstrip() for ln in body.splitlines() if ln.strip()]


def parse_rows(body: str) -> List[List[str]]:
    """표 형식 내용 → 행 목록. 탭이 있으면 탭, 없으면 쉼표(CSV 규칙)로 분리."""
    rows: List[List[str]] = []
    for ln in _lines(body):
        if "\t" in ln:
            rows.append([c.strip() for c in ln.split("\t")])
        else:
            rows.append([c.strip() for c in next(csv.reader([ln]))])
    return rows


def parse_slides(title: str, body: str) -> List[Tuple[str, List[str]]]:
    """슬라이드 형식 내용 → [(슬라이드 제목, [글머리…])]. 제목이 있으면 표지 슬라이드를 앞에 둔다."""
    slides: List[Tuple[str, List[str]]] = []
    if title.strip():
        slides.append((title.strip(), []))
    for block in re.split(r"\n\s*\n", body.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        bullets = [re.sub(r"^[-*•·]\s*", "", ln) for ln in lines[1:]]
        slides.append((lines[0], bullets))
    return slides or [("", [])]


def _number(cell: str) -> Optional[str]:
    """숫자로 해석 가능하면 정규화된 문자열, 아니면 None."""
    s = cell.strip()
    # 010-1234 / 007 처럼 앞자리 0 이 의미 있는 값은 문자열로 둔다
    return s if re.fullmatch(r"-?(0|[1-9]\d*)(\.\d+)?", s) else None


def _zip(path: Path, parts: List[Tuple[str, str]], mimetype: Optional[str] = None) -> None:
    """zip 패키지 작성. ODF/EPUB 의 mimetype 은 첫 항목·무압축이어야 한다."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        if mimetype:
            zf.writestr(zipfile.ZipInfo("mimetype"), mimetype, compress_type=zipfile.ZIP_STORED)
        for name, data in parts:
            zf.writestr(name, data)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


# ── 텍스트 계열 ───────────────────────────────────────────────────────────────

def _txt(path: Path, title: str, body: str) -> None:
    parts = [title.strip(), body.strip()]
    path.write_text("\n\n".join(p for p in parts if p) + "\n", encoding="utf-8")


def _md(path: Path, title: str, body: str) -> None:
    head = f"# {title.strip()}\n\n" if title.strip() else ""
    path.write_text(head + body.strip() + "\n", encoding="utf-8")


def _html(path: Path, title: str, body: str) -> None:
    paras = "\n".join(f"  <p>{_x(ln)}</p>" for ln in _lines(body))
    h1 = f"  <h1>{_x(title)}</h1>\n" if title.strip() else ""
    path.write_text(
        "<!doctype html>\n<html lang=\"ko\">\n<head>\n  <meta charset=\"utf-8\">\n"
        f"  <title>{_x(title or path.stem)}</title>\n"
        "  <style>body{font-family:-apple-system,'Apple SD Gothic Neo',sans-serif;"
        "max-width:760px;margin:40px auto;padding:0 16px;line-height:1.6}</style>\n"
        f"</head>\n<body>\n{h1}{paras}\n</body>\n</html>\n",
        encoding="utf-8",
    )


def _rtf_escape(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if ch in "\\{}":
            out.append("\\" + ch)
        elif code < 128:
            out.append(ch)
        else:
            for unit in _utf16_units(ch):
                out.append(f"\\u{unit if unit < 32768 else unit - 65536}?")
    return "".join(out)


def _utf16_units(ch: str) -> List[int]:
    raw = ch.encode("utf-16-be")
    return [int.from_bytes(raw[i:i + 2], "big") for i in range(0, len(raw), 2)]


def _rtf(path: Path, title: str, body: str) -> None:
    parts = [r"{\rtf1\ansi\deff0{\fonttbl{\f0\fnil Apple SD Gothic Neo;}}\uc1\f0\fs24 "]
    if title.strip():
        parts.append(r"{\b\fs36 " + _rtf_escape(title.strip()) + r"}\par\par ")
    for ln in _lines(body):
        parts.append(_rtf_escape(ln) + r"\par ")
    parts.append("}")
    path.write_text("".join(parts), encoding="ascii")


def _tex_escape(text: str) -> str:
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(rep.get(ch, ch) for ch in text)


def _tex(path: Path, title: str, body: str) -> None:
    paras = "\n\n".join(_tex_escape(ln) for ln in _lines(body))
    path.write_text(
        "\\documentclass{article}\n\\usepackage{kotex}\n"
        f"\\title{{{_tex_escape(title)}}}\n\\date{{}}\n\n\\begin{{document}}\n"
        + ("\\maketitle\n\n" if title.strip() else "")
        + paras + "\n\n\\end{document}\n",
        encoding="utf-8",
    )


def _svg(path: Path, title: str, body: str) -> None:
    lines = _lines(body)
    height = 80 + 28 * len(lines) + 40
    rows = [f'  <text x="40" y="60" font-size="28" font-weight="bold">{_x(title)}</text>']
    for i, ln in enumerate(lines):
        rows.append(f'  <text x="40" y="{110 + 28 * i}" font-size="18">{_x(ln)}</text>')
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{height}" '
        f'viewBox="0 0 800 {height}" font-family="Apple SD Gothic Neo, sans-serif">\n'
        f'  <rect width="100%" height="100%" fill="#ffffff"/>\n' + "\n".join(rows) + "\n</svg>\n",
        encoding="utf-8",
    )


def _ics_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics(path: Path, title: str, body: str) -> None:
    """일정 파일 — 내일 09:00~10:00 로 기본 생성 (캘린더 앱에서 수정)."""
    start = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    fmt = "%Y%m%dT%H%M%S"
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SecondMind//KO", "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@secondmind", f"DTSTAMP:{_now_iso().replace('-', '').replace(':', '')}",
        f"DTSTART:{start.strftime(fmt)}", f"DTEND:{(start + timedelta(hours=1)).strftime(fmt)}",
        f"SUMMARY:{_ics_escape(title or path.stem)}",
        f"DESCRIPTION:{_ics_escape(body.strip())}",
        "END:VEVENT", "END:VCALENDAR",
    ]
    path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


# ── 데이터 계열 ───────────────────────────────────────────────────────────────

def _json(path: Path, title: str, body: str) -> None:
    try:
        data = json.loads(body) if body.strip() else None
    except json.JSONDecodeError:
        data = None
    if data is None:
        data = {"title": title, "content": _lines(body)}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _xml(path: Path, title: str, body: str) -> None:
    items = "\n".join(f"    <item>{_x(ln)}</item>" for ln in _lines(body))
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<document>\n'
        f"  <title>{_x(title)}</title>\n  <content>\n{items}\n  </content>\n</document>\n",
        encoding="utf-8",
    )


def _yaml(path: Path, title: str, body: str) -> None:
    # JSON 문자열은 그대로 유효한 YAML 스칼라
    items = "\n".join(f"  - {json.dumps(ln, ensure_ascii=False)}" for ln in _lines(body))
    path.write_text(f"title: {json.dumps(title, ensure_ascii=False)}\ncontent:\n{items or '  []'}\n",
                    encoding="utf-8")


def _toml(path: Path, title: str, body: str) -> None:
    items = ",\n".join(f"  {json.dumps(ln, ensure_ascii=False)}" for ln in _lines(body))
    path.write_text(f"title = {json.dumps(title, ensure_ascii=False)}\ncontent = [\n{items}\n]\n",
                    encoding="utf-8")


def _ini(path: Path, title: str, body: str) -> None:
    out = ["[document]", f"title = {title}"]
    for ln in _lines(body):
        if "=" in ln:
            out.append(ln)
        else:
            out.append(f"line{len(out) - 1} = {ln}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def _csv(path: Path, title: str, body: str, delimiter: str = ",") -> None:
    rows = parse_rows(body) or [[title]]
    buf = io.StringIO()
    csv.writer(buf, delimiter=delimiter, lineterminator="\n").writerows(rows)
    # utf-8-sig: 엑셀에서 한글이 깨지지 않도록 BOM 포함
    path.write_text(buf.getvalue(), encoding="utf-8-sig")


def _ipynb(path: Path, title: str, body: str) -> None:
    def src(text: str) -> List[str]:
        return text.splitlines(keepends=True)
    nb = {
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": src(f"# {title}" if title else "")},
            {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
             "source": src(body.strip())},
        ],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 5,
    }
    for i, cell in enumerate(nb["cells"]):
        cell["id"] = f"cell-{i}"
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ── 코드 계열 ─────────────────────────────────────────────────────────────────

_COMMENT = {
    "py": "#", "sh": "#", "rb": "#", "r": "#", "pl": "#",
    "js": "//", "ts": "//", "java": "//", "c": "//", "cpp": "//", "h": "//", "cs": "//",
    "go": "//", "rs": "//", "swift": "//", "kt": "//", "php": "//", "dart": "//",
    "sql": "--", "lua": "--",
}
_BLOCK_COMMENT = {"css": ("/*", "*/")}
_SHEBANG = {"py": "#!/usr/bin/env python3", "sh": "#!/usr/bin/env bash"}


def _code(path: Path, title: str, body: str, ext: str) -> None:
    head: List[str] = []
    if ext in _SHEBANG:
        head.append(_SHEBANG[ext])
    if title.strip():
        if ext in _BLOCK_COMMENT:
            a, b = _BLOCK_COMMENT[ext]
            head.append(f"{a} {title.strip()} {b}")
        else:
            head.append(f"{_COMMENT[ext]} {title.strip()}")
    if ext == "php":
        head.insert(0, "<?php")
    text = "\n".join(head) + ("\n\n" if head else "") + body.strip() + "\n"
    path.write_text(text, encoding="utf-8")


# ── Office Open XML (docx / xlsx / pptx) ─────────────────────────────────────

_CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_R_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_OOXML = "application/vnd.openxmlformats-officedocument"


def _content_types(overrides: List[Tuple[str, str]]) -> str:
    body = "".join(f'<Override PartName="{p}" ContentType="{c}"/>' for p, c in overrides)
    return (_XML + f'<Types xmlns="{_CT_NS}">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f"{body}</Types>")


def _rels(items: List[Tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{i}" Type="{_R_OFFICE}/{t}" Target="{tg}"/>' for i, t, tg in items)
    return _XML + f'<Relationships xmlns="{_REL_NS}">{body}</Relationships>'


def _core_props(title: str) -> str:
    return (_XML + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f"<dc:title>{_x(title)}</dc:title><dc:creator>SecondMind</dc:creator>"
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{_now_iso()}</dcterms:created>'
            "</cp:coreProperties>")


_CORE_CT = ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml")


def _package_rels(main_target: str) -> str:
    return (_XML + f'<Relationships xmlns="{_REL_NS}">'
            f'<Relationship Id="rId1" Type="{_R_OFFICE}/officeDocument" Target="{main_target}"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/'
            'metadata/core-properties" Target="docProps/core.xml"/></Relationships>')


def _docx(path: Path, title: str, body: str) -> None:
    def para(text: str, size: Optional[int] = None, bold: bool = False) -> str:
        rpr = ""
        if size or bold:
            rpr = "<w:rPr>" + ("<w:b/>" if bold else "") + (f'<w:sz w:val="{size}"/>' if size else "") + "</w:rPr>"
        return f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{_x(text)}</w:t></w:r></w:p>'

    paras = [para(title.strip(), size=40, bold=True)] if title.strip() else []
    paras += [para(ln) for ln in _lines(body)]
    document = (
        _XML + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        f'xmlns:r="{_R_OFFICE}"><w:body>{"".join(paras) or "<w:p/>"}'
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/>'
        "</w:sectPr></w:body></w:document>"
    )
    _zip(path, [
        ("[Content_Types].xml", _content_types([
            ("/word/document.xml", f"{_OOXML}.wordprocessingml.document.main+xml"), _CORE_CT])),
        ("_rels/.rels", _package_rels("word/document.xml")),
        ("docProps/core.xml", _core_props(title)),
        ("word/document.xml", document),
    ])


def _col_name(idx: int) -> str:
    name = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        name = chr(65 + rem) + name
    return name


def _sheet_name(title: str) -> str:
    name = re.sub(r"[\[\]:*?/\\]", "", title).strip()[:31]
    return name or "Sheet1"


def _xlsx(path: Path, title: str, body: str) -> None:
    rows = parse_rows(body) or [[title or ""]]
    xml_rows = []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, val in enumerate(row):
            ref = f"{_col_name(c)}{r}"
            style = ' s="1"' if r == 1 and len(rows) > 1 else ""
            num = _number(val)
            if num is not None:
                cells.append(f'<c r="{ref}"{style}><v>{num}</v></c>')
            elif val:
                cells.append(f'<c r="{ref}"{style} t="inlineStr"><is><t xml:space="preserve">{_x(val)}</t></is></c>')
        xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    sheet = (_XML + '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>')
    workbook = (_XML + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                f'xmlns:r="{_R_OFFICE}"><sheets>'
                f'<sheet name="{_x(_sheet_name(title))}" sheetId="1" r:id="rId1"/></sheets></workbook>')
    styles = (_XML + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
              '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
              '<fills count="2"><fill><patternFill patternType="none"/></fill>'
              '<fill><patternFill patternType="gray125"/></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
              '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
              "</styleSheet>")
    _zip(path, [
        ("[Content_Types].xml", _content_types([
            ("/xl/workbook.xml", f"{_OOXML}.spreadsheetml.sheet.main+xml"),
            ("/xl/worksheets/sheet1.xml", f"{_OOXML}.spreadsheetml.worksheet+xml"),
            ("/xl/styles.xml", f"{_OOXML}.spreadsheetml.styles+xml"), _CORE_CT])),
        ("_rels/.rels", _package_rels("xl/workbook.xml")),
        ("docProps/core.xml", _core_props(title)),
        ("xl/workbook.xml", workbook),
        ("xl/_rels/workbook.xml.rels", _rels([("rId1", "worksheet", "worksheets/sheet1.xml"),
                                               ("rId2", "styles", "styles.xml")])),
        ("xl/worksheets/sheet1.xml", sheet),
        ("xl/styles.xml", styles),
    ])


_P_NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
         f'xmlns:r="{_R_OFFICE}" '
         'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
_EMPTY_TREE = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
               '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
               '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')


def _theme() -> str:
    def clr(tag: str, val: str) -> str:
        return f"<a:{tag}><a:srgbClr val=\"{val}\"/></a:{tag}>"
    colors = (
        '<a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1>'
        '<a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1>'
        + clr("dk2", "44546A") + clr("lt2", "E7E6E6") + clr("accent1", "4472C4") + clr("accent2", "ED7D31")
        + clr("accent3", "A5A5A5") + clr("accent4", "FFC000") + clr("accent5", "5B9BD5") + clr("accent6", "70AD47")
        + clr("hlink", "0563C1") + clr("folHlink", "954F72")
    )
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = f'<a:ln w="6350">{fill}</a:ln>'
    effect = "<a:effectStyle><a:effectLst/></a:effectStyle>"
    font = '<a:latin typeface="{0}"/><a:ea typeface=""/><a:cs typeface=""/>'
    return (_XML + '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="SecondMind">'
            f'<a:themeElements><a:clrScheme name="SecondMind">{colors}</a:clrScheme>'
            f'<a:fontScheme name="SecondMind"><a:majorFont>{font.format("Calibri Light")}</a:majorFont>'
            f'<a:minorFont>{font.format("Calibri")}</a:minorFont></a:fontScheme>'
            f'<a:fmtScheme name="SecondMind"><a:fillStyleLst>{fill * 3}</a:fillStyleLst>'
            f"<a:lnStyleLst>{line * 3}</a:lnStyleLst><a:effectStyleLst>{effect * 3}</a:effectStyleLst>"
            f"<a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>")


def _pptx_shape(sid: int, name: str, x: int, y: int, cx: int, cy: int, paras: str) -> str:
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" rtlCol="0"><a:normAutofit/></a:bodyPr><a:lstStyle/>{paras}</p:txBody></p:sp>')


def _pptx_run(text: str, size: int, bold: bool = False) -> str:
    b = ' b="1"' if bold else ""
    return f'<a:r><a:rPr lang="ko-KR" sz="{size}"{b} dirty="0"/><a:t>{_x(text)}</a:t></a:r>'


def _pptx(path: Path, title: str, body: str) -> None:
    slides = parse_slides(title, body)
    W, H = 12192000, 6858000
    slide_parts: List[Tuple[str, str]] = []
    for i, (heading, bullets) in enumerate(slides, start=1):
        shapes = ""
        if not bullets:   # 표지/제목만 있는 슬라이드 → 가운데
            p = f'<a:p><a:pPr algn="ctr"/>{_pptx_run(heading, 4400, True)}</a:p>'
            shapes += _pptx_shape(2, "Title", 838200, 2400000, W - 1676400, 1500000, p)
        else:
            p = f"<a:p>{_pptx_run(heading, 3600, True)}</a:p>"
            shapes += _pptx_shape(2, "Title", 838200, 457200, W - 1676400, 1100000, p)
            items = "".join(
                '<a:p><a:pPr marL="342900" indent="-342900"><a:buFont typeface="Arial"/><a:buChar char="&#8226;"/></a:pPr>'
                f"{_pptx_run(b, 2400)}</a:p>" for b in bullets
            )
            shapes += _pptx_shape(3, "Body", 838200, 1700000, W - 1676400, H - 2400000, items)
        slide = (_XML + f"<p:sld {_P_NS}><p:cSld><p:spTree>{_EMPTY_TREE}{shapes}</p:spTree></p:cSld>"
                 "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>")
        slide_parts.append((f"ppt/slides/slide{i}.xml", slide))
        slide_parts.append((f"ppt/slides/_rels/slide{i}.xml.rels",
                            _rels([("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")])))

    n = len(slides)
    sld_ids = "".join(f'<p:sldId id="{255 + i}" r:id="rId{2 + i}"/>' for i in range(1, n + 1))
    presentation = (_XML + f'<p:presentation {_P_NS} saveSubsetFonts="1">'
                    '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
                    f"<p:sldIdLst>{sld_ids}</p:sldIdLst>"
                    f'<p:sldSz cx="{W}" cy="{H}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
    pres_rels = _rels([("rId1", "slideMaster", "slideMasters/slideMaster1.xml"),
                       ("rId2", "theme", "theme/theme1.xml")]
                      + [(f"rId{2 + i}", "slide", f"slides/slide{i}.xml") for i in range(1, n + 1)])
    master = (_XML + f"<p:sldMaster {_P_NS}><p:cSld><p:bg><p:bgRef idx=\"1001\"><a:schemeClr val=\"bg1\"/></p:bgRef></p:bg>"
              f"<p:spTree>{_EMPTY_TREE}</p:spTree></p:cSld>"
              '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
              'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
              '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
    layout = (_XML + f'<p:sldLayout {_P_NS} type="blank" preserve="1"><p:cSld name="Blank">'
              f"<p:spTree>{_EMPTY_TREE}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>")

    pml = f"{_OOXML}.presentationml"
    overrides = [("/ppt/presentation.xml", f"{pml}.presentation.main+xml"),
                 ("/ppt/slideMasters/slideMaster1.xml", f"{pml}.slideMaster+xml"),
                 ("/ppt/slideLayouts/slideLayout1.xml", f"{pml}.slideLayout+xml"),
                 ("/ppt/theme/theme1.xml", f"{_OOXML}.theme+xml"), _CORE_CT]
    overrides += [(f"/ppt/slides/slide{i}.xml", f"{pml}.slide+xml") for i in range(1, n + 1)]
    _zip(path, [
        ("[Content_Types].xml", _content_types(overrides)),
        ("_rels/.rels", _package_rels("ppt/presentation.xml")),
        ("docProps/core.xml", _core_props(title)),
        ("ppt/presentation.xml", presentation),
        ("ppt/_rels/presentation.xml.rels", pres_rels),
        ("ppt/slideMasters/slideMaster1.xml", master),
        ("ppt/slideMasters/_rels/slideMaster1.xml.rels",
         _rels([("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", "theme", "../theme/theme1.xml")])),
        ("ppt/slideLayouts/slideLayout1.xml", layout),
        ("ppt/slideLayouts/_rels/slideLayout1.xml.rels",
         _rels([("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")])),
        ("ppt/theme/theme1.xml", _theme()),
    ] + slide_parts)


# ── OpenDocument (odt / ods / odp) ───────────────────────────────────────────

_ODF_NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
           'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
           'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
           'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
           'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
           'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
           'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
           'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
           'office:version="1.2"')
_ODF_MIME = "application/vnd.oasis.opendocument"


def _odf(path: Path, kind: str, automatic: str, body_xml: str, styles_xml: Optional[str] = None) -> None:
    mime = f"{_ODF_MIME}.{kind}"
    entries = [("/", mime), ("content.xml", "text/xml")] + ([("styles.xml", "text/xml")] if styles_xml else [])
    manifest = (_XML + '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
                'manifest:version="1.2">'
                + "".join(f'<manifest:file-entry manifest:full-path="{p}" manifest:media-type="{m}"/>' for p, m in entries)
                + "</manifest:manifest>")
    content = (_XML + f"<office:document-content {_ODF_NS}>"
               f"<office:automatic-styles>{automatic}</office:automatic-styles>"
               f"<office:body>{body_xml}</office:body></office:document-content>")
    parts = [("META-INF/manifest.xml", manifest), ("content.xml", content)]
    if styles_xml:
        parts.append(("styles.xml", _XML + f"<office:document-styles {_ODF_NS}>{styles_xml}</office:document-styles>"))
    _zip(path, parts, mimetype=mime)


def _odt(path: Path, title: str, body: str) -> None:
    auto = ('<style:style style:name="Title" style:family="paragraph">'
            '<style:text-properties fo:font-size="20pt" fo:font-weight="bold" '
            'style:font-size-asian="20pt" style:font-weight-asian="bold"/></style:style>')
    paras = f'<text:p text:style-name="Title">{_x(title)}</text:p>' if title.strip() else ""
    paras += "".join(f"<text:p>{_x(ln)}</text:p>" for ln in _lines(body))
    _odf(path, "text", auto, f"<office:text>{paras or '<text:p/>'}</office:text>")


def _ods(path: Path, title: str, body: str) -> None:
    rows = parse_rows(body) or [[title or ""]]
    width = max(len(r) for r in rows)
    out = []
    for row in rows:
        cells = []
        for val in row + [""] * (width - len(row)):
            num = _number(val)
            if num is not None:
                cells.append(f'<table:table-cell office:value-type="float" office:value="{num}"><text:p>{num}</text:p></table:table-cell>')
            elif val:
                cells.append(f'<table:table-cell office:value-type="string"><text:p>{_x(val)}</text:p></table:table-cell>')
            else:
                cells.append("<table:table-cell/>")
        out.append(f"<table:table-row>{''.join(cells)}</table:table-row>")
    table = (f'<office:spreadsheet><table:table table:name="{_x(_sheet_name(title))}">'
             f'<table:table-column table:number-columns-repeated="{width}"/>{"".join(out)}'
             "</table:table></office:spreadsheet>")
    _odf(path, "spreadsheet", "", table)


def _odp(path: Path, title: str, body: str) -> None:
    auto = ('<style:style style:name="TT" style:family="text"><style:text-properties fo:font-size="36pt" '
            'fo:font-weight="bold" style:font-size-asian="36pt" style:font-weight-asian="bold"/></style:style>'
            '<style:style style:name="TB" style:family="text"><style:text-properties fo:font-size="22pt" '
            'style:font-size-asian="22pt"/></style:style>')
    pages = []
    for i, (heading, bullets) in enumerate(parse_slides(title, body), start=1):
        y = "6.5cm" if not bullets else "1.2cm"
        frames = (f'<draw:frame svg:x="2cm" svg:y="{y}" svg:width="24cm" svg:height="2.5cm">'
                  f'<draw:text-box><text:p><text:span text:style-name="TT">{_x(heading)}</text:span></text:p>'
                  "</draw:text-box></draw:frame>")
        if bullets:
            items = "".join(f'<text:p><text:span text:style-name="TB">• {_x(b)}</text:span></text:p>' for b in bullets)
            frames += ('<draw:frame svg:x="2cm" svg:y="4.2cm" svg:width="24cm" svg:height="10cm">'
                       f"<draw:text-box>{items}</draw:text-box></draw:frame>")
        pages.append(f'<draw:page draw:name="page{i}" draw:master-page-name="Default">{frames}</draw:page>')
    styles = ('<office:automatic-styles><style:page-layout style:name="PM1">'
              '<style:page-layout-properties fo:page-width="28cm" fo:page-height="15.75cm" '
              'style:print-orientation="landscape"/></style:page-layout></office:automatic-styles>'
              '<office:master-styles><style:master-page style:name="Default" style:page-layout-name="PM1"/>'
              "</office:master-styles>")
    _odf(path, "presentation", auto, f"<office:presentation>{''.join(pages)}</office:presentation>", styles)


# ── EPUB 3 ───────────────────────────────────────────────────────────────────

def _epub(path: Path, title: str, body: str) -> None:
    name = title.strip() or path.stem
    xhtml_head = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
                  '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
                  f'xml:lang="ko" lang="ko"><head><meta charset="utf-8"/><title>{_x(name)}</title></head><body>')
    chapter = (xhtml_head + f"<h1>{_x(name)}</h1>"
               + "".join(f"<p>{_x(ln)}</p>" for ln in _lines(body)) + "</body></html>")
    nav = (xhtml_head + '<nav epub:type="toc" id="toc"><h1>목차</h1><ol>'
           f'<li><a href="chapter1.xhtml">{_x(name)}</a></li></ol></nav></body></html>')
    opf = (_XML + '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="ko">'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f'<dc:identifier id="bookid">urn:uuid:{uuid.uuid4()}</dc:identifier>'
           f"<dc:title>{_x(name)}</dc:title><dc:language>ko</dc:language>"
           f'<meta property="dcterms:modified">{_now_iso()}</meta></metadata>'
           '<manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
           '<item id="ch1" href="chapter1.xhtml" media-type="application/xhtml+xml"/></manifest>'
           '<spine><itemref idref="ch1"/></spine></package>')
    container = (_XML + '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
                 "</rootfiles></container>")
    _zip(path, [("META-INF/container.xml", container), ("OEBPS/content.opf", opf),
                ("OEBPS/nav.xhtml", nav), ("OEBPS/chapter1.xhtml", chapter)],
         mimetype="application/epub+zip")


# ── PDF (stdlib 직접 작성, 한글 지원) ─────────────────────────────────────────
# 한글은 비임베드 CID 폰트(Adobe-Korea1 + UniKS-UCS2-H)로 표현 — 뷰어가 시스템 한글 폰트로 대체한다.

_PDF_FONT = "HYGoThic-Medium"
_PAGE_W, _PAGE_H, _MARGIN = 595, 842, 56


def _char_w(ch: str) -> float:
    """글자 폭 (em 비율). W 배열과 일치: CID 1~95 (ASCII) = 0.5, 그 외 = 1.0."""
    return 0.5 if " " <= ch <= "~" else 1.0


def _wrap(text: str, size: float, width: float) -> List[str]:
    out, cur, cur_w = [], "", 0.0
    for ch in text:
        w = _char_w(ch) * size
        if cur and cur_w + w > width:
            # 영문 단어 중간이면 마지막 공백에서 끊는다
            cut = cur.rfind(" ")
            if ch != " " and 0 < cut and cur[-1] != " ":
                out.append(cur[:cut])
                cur = cur[cut + 1:]
            else:
                out.append(cur.rstrip())
                cur = ""
            cur_w = sum(_char_w(c) for c in cur) * size
            if ch == " " and not cur:
                continue
        cur += ch
        cur_w += w
    out.append(cur)
    return out


def _pdf_hex(text: str) -> str:
    # UCS-2: BMP 밖 글자는 '?' 로 대체
    safe = "".join(ch if ord(ch) < 0x10000 else "?" for ch in text)
    return "<" + safe.encode("utf-16-be").hex().upper() + ">"


def _pdf(path: Path, title: str, body: str) -> None:
    width = _PAGE_W - 2 * _MARGIN
    lines: List[Tuple[str, float]] = []      # (텍스트, 크기)
    if title.strip():
        lines += [(ln, 20.0) for ln in _wrap(title.strip(), 20, width)]
        lines.append(("", 11.0))
    for para in body.splitlines():
        if not para.strip():
            lines.append(("", 11.0))
            continue
        lines += [(ln, 11.0) for ln in _wrap(para.rstrip(), 11, width)]

    pages: List[List[str]] = [[]]
    y = _PAGE_H - _MARGIN
    for text, size in lines:
        lead = size * 1.6
        if y - lead < _MARGIN:
            pages.append([])
            y = _PAGE_H - _MARGIN
        y -= lead
        if text:
            pages[-1].append(f"BT /F1 {size:g} Tf {_MARGIN} {y:.1f} Td {_pdf_hex(text)} Tj ET")

    objs: Dict[int, bytes] = {}
    objs[3] = (f"<< /Type /Font /Subtype /Type0 /BaseFont /{_PDF_FONT} /Encoding /UniKS-UCS2-H "
               "/DescendantFonts [4 0 R] >>").encode()
    objs[4] = (f"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /{_PDF_FONT} "
               "/CIDSystemInfo << /Registry (Adobe) /Ordering (Korea1) /Supplement 2 >> "
               "/FontDescriptor 5 0 R /DW 1000 /W [1 95 500 8094 8190 500] >>").encode()
    objs[5] = (f"<< /Type /FontDescriptor /FontName /{_PDF_FONT} /Flags 4 /FontBBox [-6 -145 1003 880] "
               "/ItalicAngle 0 /Ascent 880 /Descent -120 /CapHeight 880 /StemV 93 "
               "/Style << /Panose <000001000600000000000000> >> >>").encode()
    kids = []
    next_id = 6
    for page in pages:
        stream = "\n".join(page).encode("latin-1")
        content_id, page_id = next_id, next_id + 1
        next_id += 2
        objs[content_id] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
        objs[page_id] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_W} {_PAGE_H}] "
                         f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>").encode()
        kids.append(f"{page_id} 0 R")
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    info_id = next_id
    objs[info_id] = (f"<< /Title {_pdf_hex(title or path.stem)} /Producer (SecondMind) >>").encode()

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for oid in sorted(objs):
        offsets[oid] = len(out)
        out += f"{oid} 0 obj\n".encode() + objs[oid] + b"\nendobj\n"
    xref = len(out)
    size = max(objs) + 1
    out += f"xref\n0 {size}\n0000000000 65535 f \n".encode()
    for oid in range(1, size):
        out += f"{offsets[oid]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {size} /Root 1 0 R /Info {info_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))


# ── 형식 레지스트리 ───────────────────────────────────────────────────────────

_F = FileFormat
FORMATS: Dict[str, FileFormat] = {f.ext: f for f in [
    _F("pdf", "PDF 문서", "문서"),
    _F("docx", "Word 문서", "문서"),
    _F("odt", "OpenDocument 텍스트", "문서"),
    _F("rtf", "서식 있는 텍스트 (RTF)", "문서"),
    _F("html", "웹 페이지 (HTML)", "문서"),
    _F("md", "마크다운", "문서"),
    _F("txt", "일반 텍스트", "문서"),
    _F("epub", "전자책 (EPUB)", "문서"),
    _F("tex", "LaTeX", "문서"),
    _F("xlsx", "Excel 통합 문서", "표"),
    _F("ods", "OpenDocument 스프레드시트", "표"),
    _F("csv", "CSV (쉼표 구분)", "표"),
    _F("tsv", "TSV (탭 구분)", "표"),
    _F("pptx", "PowerPoint 프레젠테이션", "슬라이드"),
    _F("odp", "OpenDocument 프레젠테이션", "슬라이드"),
    _F("json", "JSON", "데이터"),
    _F("xml", "XML", "데이터"),
    _F("yaml", "YAML", "데이터"),
    _F("toml", "TOML", "데이터"),
    _F("ini", "INI 설정", "데이터"),
    _F("ipynb", "Jupyter 노트북", "데이터"),
    _F("py", "Python", "코드"),
    _F("js", "JavaScript", "코드"),
    _F("ts", "TypeScript", "코드"),
    _F("java", "Java", "코드"),
    _F("c", "C", "코드"),
    _F("cpp", "C++", "코드"),
    _F("h", "C/C++ 헤더", "코드"),
    _F("cs", "C#", "코드"),
    _F("go", "Go", "코드"),
    _F("rs", "Rust", "코드"),
    _F("swift", "Swift", "코드"),
    _F("kt", "Kotlin", "코드"),
    _F("rb", "Ruby", "코드"),
    _F("php", "PHP", "코드"),
    _F("dart", "Dart", "코드"),
    _F("lua", "Lua", "코드"),
    _F("r", "R", "코드"),
    _F("pl", "Perl", "코드"),
    _F("sh", "셸 스크립트", "코드"),
    _F("sql", "SQL", "코드"),
    _F("css", "CSS", "코드"),
    _F("svg", "SVG 이미지", "기타"),
    _F("ics", "캘린더 일정 (ICS)", "기타"),
    _F("log", "로그", "기타"),
]}

_WRITERS: Dict[str, Callable[[Path, str, str], None]] = {
    "pdf": _pdf, "docx": _docx, "odt": _odt, "rtf": _rtf, "html": _html, "md": _md, "txt": _txt,
    "epub": _epub, "tex": _tex, "xlsx": _xlsx, "ods": _ods, "csv": _csv,
    "tsv": lambda p, t, b: _csv(p, t, b, delimiter="\t"),
    "pptx": _pptx, "odp": _odp, "json": _json, "xml": _xml, "yaml": _yaml, "toml": _toml, "ini": _ini,
    "ipynb": _ipynb, "svg": _svg, "ics": _ics, "log": _txt,
}
for _ext in _COMMENT.keys() | _BLOCK_COMMENT.keys():
    _WRITERS[_ext] = (lambda e: lambda p, t, b: _code(p, t, b, e))(_ext)


def formats_by_group() -> List[Tuple[str, List[FileFormat]]]:
    groups: Dict[str, List[FileFormat]] = {g: [] for g in GROUP_ORDER}
    for fmt in FORMATS.values():
        groups[fmt.group].append(fmt)
    return [(g, groups[g]) for g in GROUP_ORDER if groups[g]]


_BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_filename(name: str, ext: str) -> str:
    """파일 이름 정리 + 확장자 보장. 비어 있으면 '새 파일'."""
    ext = ext.lower().lstrip(".")
    stem = _BAD_NAME.sub("", name).strip().strip(".")
    if stem.lower().endswith("." + ext):
        stem = stem[: -(len(ext) + 1)]
    return f"{stem or '새 파일'}.{ext}"


def create_file(directory, filename: str, ext: str, title: str = "", body: str = "",
                overwrite: bool = False) -> Path:
    """새 파일을 만들고 경로를 반환한다.

    Raises:
        ValueError: 지원하지 않는 형식
        FileExistsError: 같은 이름의 파일이 있고 overwrite=False
    """
    ext = ext.lower().lstrip(".")
    if ext not in FORMATS:
        raise ValueError(f"지원하지 않는 파일 형식입니다: .{ext}")
    directory = Path(directory).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / safe_filename(filename, ext)
    if path.exists() and not overwrite:
        raise FileExistsError(str(path))
    # 실패 시 반쯤 쓰인 파일이 남지 않도록 임시 파일에 먼저 작성
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        _WRITERS[ext](tmp, title or "", body or "")
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path
