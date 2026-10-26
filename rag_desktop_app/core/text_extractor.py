from typing import List
from schemas import PageText


class TextExtractor:

    @staticmethod
    def extract(file_path: str, file_type: str) -> List[PageText]:
        if file_type == "PDF":
            return TextExtractor._extract_pdf(file_path)
        elif file_type == "DOCX":
            return TextExtractor._extract_docx(file_path)
        else:
            raise ValueError(f"지원하지 않는 파일 형식: {file_type}")

    @staticmethod
    def _extract_pdf(file_path: str) -> List[PageText]:
        import fitz  # PyMuPDF
        pages: List[PageText] = []
        doc = fitz.open(file_path)
        if doc.is_encrypted:
            raise ValueError("암호화된 PDF는 지원하지 않습니다.")
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text("text")
            if text.strip():
                pages.append(PageText(page_num=page_num, raw_text=text))
        doc.close()
        if not pages:
            raise ValueError("텍스트를 추출할 수 없는 문서입니다.")
        return pages

    @staticmethod
    def _extract_docx(file_path: str) -> List[PageText]:
        from docx import Document
        doc = Document(file_path)
        text_parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text for cell in row.cells)
                if row_text.strip():
                    text_parts.append(row_text)
        if not text_parts:
            raise ValueError("텍스트를 추출할 수 없는 문서입니다.")
        return [PageText(page_num=None, raw_text="\n".join(text_parts))]
