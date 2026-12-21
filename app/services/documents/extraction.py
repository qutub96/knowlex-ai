
from dataclasses import dataclass
from io import BytesIO
from zipfile import BadZipFile

from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml.etree import XMLSyntaxError
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError


class DocumentExtractionError(ValueError):
    """Raised when document text extraction fails."""


@dataclass(frozen=True)
class ExtractionResult:
    """Contains extracted document text and basic extraction metadata."""

    text: str
    file_type: str
    page_count: int | None
    character_count: int


def extract_document_text(
    content: bytes,
    file_type: str,
) -> ExtractionResult:
    """
    Extract text from a PDF, DOCX, or TXT document.

    Args:
        content: Original document bytes.
        file_type: Document extension, with or without a leading dot.

    Returns:
        ExtractionResult containing extracted text and metadata.

    Raises:
        DocumentExtractionError: If the format is unsupported,
            the content is empty, or extraction fails.
    """

    if not isinstance(content, bytes) or not content:
        raise DocumentExtractionError(
            "Document content must not be empty."
        )

    normalized_type = file_type.lower().strip().lstrip(".")

    if normalized_type == "pdf":
        text, page_count = _extract_pdf(content)

    elif normalized_type == "docx":
        text = _extract_docx(content)
        page_count = None

    elif normalized_type == "txt":
        text = _extract_txt(content)
        page_count = None

    else:
        raise DocumentExtractionError(
            "Unsupported file type. Only PDF, DOCX, and TXT are supported."
        )

    return ExtractionResult(
        text=text,
        file_type=normalized_type,
        page_count=page_count,
        character_count=len(text),
    )


def _extract_pdf(content: bytes) -> tuple[str, int]:
    """Extract text from PDF pages while preserving page boundaries."""

    try:
        reader = PdfReader(BytesIO(content), strict=True)

        if reader.is_encrypted:
            raise DocumentExtractionError(
                "Password-protected PDF files are not supported."
            )

        page_count = len(reader.pages)

        page_text = [
            page.extract_text() or ""
            for page in reader.pages
        ]

        text = "\n\n".join(page_text).strip()

        return text, page_count

    except DocumentExtractionError:
        raise

    except (PdfReadError, FileNotDecryptedError, ValueError, OSError) as exc:
        raise DocumentExtractionError(
            "Unable to read or extract text from the PDF document."
        ) from exc


def _extract_docx(content: bytes) -> str:
    """Extract paragraphs and tables in their original document-body order."""

    try:
        document = DocxDocument(BytesIO(content))
        extracted_blocks = []

        for element in document.element.body.iterchildren():

            if element.tag.endswith("}p"):
                paragraph = Paragraph(element, document)
                text = paragraph.text.strip()

                if text:
                    extracted_blocks.append(text)

            elif element.tag.endswith("}tbl"):
                table = Table(element, document)

                for row in table.rows:
                    cells = [
                        cell.text.strip()
                        for cell in row.cells
                    ]

                    row_text = "\t".join(cells).strip()

                    if row_text:
                        extracted_blocks.append(row_text)

        return "\n\n".join(extracted_blocks)

    except (
        BadZipFile,
        KeyError,
        OSError,
        ValueError,
        PackageNotFoundError,
        XMLSyntaxError,
    ) as exc:
        raise DocumentExtractionError(
            "Unable to read or extract text from the DOCX document."
        ) from exc


def _extract_txt(content: bytes) -> str:
    """Decode UTF-8 text, including files with a UTF-8 BOM."""

    try:
        return content.decode("utf-8-sig", errors="strict").strip()

    except UnicodeDecodeError as exc:
        raise DocumentExtractionError(
            "Text documents must use valid UTF-8 encoding."
        ) from exc
