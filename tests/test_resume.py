import io
import zipfile

import pytest
from docx import Document
from pypdf import PdfWriter

from careeriq import resume
from careeriq.resume import ResumeError, read_resume

TEXT = "Data analyst with Python and SQL experience in retail reporting. " * 3


def docx_bytes(document) -> bytes:
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def pdf_bytes(pages=1, password=None) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    if password:
        writer.encrypt(password, algorithm="RC4-128")
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_docx_paragraphs_and_tables_are_read():
    document = Document()
    document.add_paragraph(TEXT)
    document.add_table(rows=1, cols=1).cell(0, 0).text = "Power BI"
    text = read_resume(docx_bytes(document))
    assert "Data analyst" in text and "Power BI" in text


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"plain text", "not a PDF or Word"),
        (b"%PDF-1.7 broken", "could not be opened"),
        (b"PK broken", "could not be opened"),
        (pdf_bytes(), "scanned image"),
        (pdf_bytes(pages=16), "more than 15 pages"),
        (pdf_bytes(password="secret"), "password protected"),
        (b"%PDF" + b"0" * resume.MAX_BYTES, "over 5 MB"),
    ],
)
def test_unreadable_files_are_explained(data, message):
    with pytest.raises(ResumeError, match=message):
        read_resume(data)


def test_word_file_that_unpacks_too_large_is_refused(monkeypatch):
    monkeypatch.setattr(resume, "MAX_UNPACKED_BYTES", 10)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", "x" * 11)
    with pytest.raises(ResumeError, match="too large"):
        read_resume(buffer.getvalue())
