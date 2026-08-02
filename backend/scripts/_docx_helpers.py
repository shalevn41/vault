"""Shared RTL-aware .docx builders, used by every demo-document generator script."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement


def set_rtl(paragraph) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    pPr.append(bidi)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def add_heading(doc: Document, text: str, level: int) -> None:
    p = doc.add_heading(text, level=level)
    set_rtl(p)


def add_paragraph(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text)
    set_rtl(p)


def add_numbered(doc: Document, items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(item, style="List Number")
        set_rtl(p)


def build_docx(spec: dict, numbered_section: str = "שלבי הנוהל") -> Document:
    """spec: {"title": str, "sections": [(heading, [paragraphs]), ...]}.
    The section named `numbered_section` renders as a numbered list; every
    other section renders as plain paragraphs."""
    doc = Document()
    add_heading(doc, spec["title"], level=1)
    for heading, paragraphs in spec["sections"]:
        add_heading(doc, heading, level=2)
        if heading == numbered_section:
            add_numbered(doc, paragraphs)
        else:
            for para in paragraphs:
                add_paragraph(doc, para)
    return doc


def generate_docs(docs: list[dict], output_dir: Path, repo_root: Path) -> None:
    output_dir.mkdir(exist_ok=True)
    for spec in docs:
        doc = build_docx(spec)
        out_path = output_dir / spec["filename"]
        doc.save(out_path)
        print(f"created: {out_path.relative_to(repo_root)}")
