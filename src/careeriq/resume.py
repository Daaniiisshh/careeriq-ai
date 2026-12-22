"""Read the text of an uploaded CV. Everything happens in memory; nothing is saved."""

import io
import zipfile

from docx import Document
from docx.table import Table
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 15
# A .docx is a zip file, so a small upload can unpack into something enormous.
MAX_UNPACKED_BYTES = 50 * 1024 * 1024
MIN_CHARACTERS = 100


class ResumeError(ValueError):
    """The CV could not be read. The message is written for the person who uploaded it."""


def read_resume(data: bytes) -> str:
    """Return the CV's text. The type is judged by the content, not by the file name."""
    if len(data) > MAX_BYTES:
        raise ResumeError("This file is over 5 MB. Please upload a smaller one.")
    if data.startswith(b"%PDF"):
        text = _read(_pdf_text, data)
    elif data.startswith(b"PK"):
        text = _read(_docx_text, data)
    else:
        raise ResumeError("This is not a PDF or Word (.docx) file.")
    if len(text.strip()) < MIN_CHARACTERS:
        raise ResumeError(
            "Almost no text was found. The CV may be a scanned image. "
            "Export it from Word as a PDF, or paste the text instead."
        )
    return text


def _read(reader, data: bytes) -> str:
    try:
        return reader(data)
    except ResumeError:
        raise
    except Exception as error:
        # Damaged files make the PDF and Word libraries raise many unrelated errors.
        raise ResumeError(
            "This file could not be opened. It may be damaged. Try pasting the text instead."
        ) from error


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    # Many PDFs are encrypted with an empty password only to restrict printing.
    if reader.is_encrypted and not reader.decrypt(""):
        raise ResumeError("This PDF is password protected. Remove the password and try again.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ResumeError(f"This PDF has more than {MAX_PDF_PAGES} pages. Is it the right file?")
    return "\n".join(page.extract_text() for page in reader.pages)


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED_BYTES:
            raise ResumeError("This Word file is too large to read. Try a PDF instead.")
    return "\n".join(_block_texts(Document(io.BytesIO(data))))


def _block_texts(container):
    """Yield paragraphs and table cells in order, as many CV templates are built from tables."""
    for block in container.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                for cell in row.cells:
                    yield from _block_texts(cell)
        else:
            yield block.text
