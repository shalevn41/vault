import io

from docx import Document as DocxDocument
from pypdf import PdfReader

PDF_MIME_TYPES = {"application/pdf"}
DOCX_MIME_TYPES = {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


class ParsingError(Exception):
    pass


def parse_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:
        raise ParsingError(f"could not read PDF: {exc}") from exc

    text = "\n\n".join(p.strip() for p in pages if p.strip())
    if not text.strip():
        raise ParsingError("PDF contains no extractable text")
    return text


def parse_docx(data: bytes) -> str:
    try:
        doc = DocxDocument(io.BytesIO(data))
    except Exception as exc:
        raise ParsingError(f"could not read DOCX: {exc}") from exc

    paragraphs: list[str] = []
    for p in doc.paragraphs:
        content = p.text.strip()
        if not content:
            continue
        # Preserve headings: mark them explicitly so downstream chunking
        # treats them as natural paragraph boundaries and RAG citations
        # can recognize document structure.
        if p.style is not None and p.style.name.startswith("Heading"):
            paragraphs.append(f"## {content}")
        else:
            paragraphs.append(content)

    text = "\n\n".join(paragraphs)
    if not text.strip():
        raise ParsingError("DOCX contains no extractable text")
    return text


def parse_document(data: bytes, mime_type: str) -> str:
    if mime_type in PDF_MIME_TYPES:
        return parse_pdf(data)
    if mime_type in DOCX_MIME_TYPES:
        return parse_docx(data)
    raise ParsingError(f"unsupported mime type: {mime_type}")
