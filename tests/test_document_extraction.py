
from io import BytesIO

import pytest
from docx import Document as DocxDocument
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from app.services.documents.extraction import (
    DocumentExtractionError,
    ExtractionResult,
    extract_document_text,
)


def create_pdf(pages: list[str]) -> bytes:
    """Generate a valid PDF containing selectable text."""

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)

    for page_text in pages:
        pdf.drawString(72, 750, page_text)
        pdf.showPage()

    pdf.save()
    return buffer.getvalue()


def create_docx() -> bytes:
    """Generate a DOCX containing paragraphs and a table."""

    document = DocxDocument()

    document.add_paragraph("Knowlex AI document extraction test.")
    document.add_paragraph("This is a second paragraph.")

    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Product"
    table.cell(0, 1).text = "Price"
    table.cell(1, 0).text = "Notebook"
    table.cell(1, 1).text = "$10"

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def create_encrypted_pdf() -> bytes:
    """Generate a valid password-protected PDF."""

    buffer = BytesIO()

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("test-password")
    writer.write(buffer)

    return buffer.getvalue()


def test_extract_txt_successfully():
    content = b"Knowlex AI extracts plain text."

    result = extract_document_text(content, "txt")

    assert isinstance(result, ExtractionResult)
    assert result.text == "Knowlex AI extracts plain text."
    assert result.file_type == "txt"
    assert result.page_count is None
    assert result.character_count == len(result.text)


def test_extract_txt_with_utf8_bom():
    content = b"\xef\xbb\xbfKnowlex AI UTF-8 test."

    result = extract_document_text(content, ".txt")

    assert result.text == "Knowlex AI UTF-8 test."


def test_extract_txt_with_unicode():
    content = "Knowlex AI — document intelligence. اردو".encode("utf-8")

    result = extract_document_text(content, "txt")

    assert result.text == "Knowlex AI — document intelligence. اردو"


def test_reject_invalid_utf8():
    content = b"\xff\xfe\xfa"

    with pytest.raises(
        DocumentExtractionError,
        match="valid UTF-8",
    ):
        extract_document_text(content, "txt")


def test_extract_pdf_successfully():
    content = create_pdf(["Knowlex AI PDF extraction test."])

    result = extract_document_text(content, "pdf")

    assert result.file_type == "pdf"
    assert result.page_count == 1
    assert "Knowlex AI PDF extraction test." in result.text
    assert result.character_count == len(result.text)


def test_extract_pdf_multiple_pages():
    content = create_pdf(
        [
            "First page of the document.",
            "Second page of the document.",
            "Third page of the document.",
        ]
    )

    result = extract_document_text(content, "pdf")

    assert result.page_count == 3
    assert "First page of the document." in result.text
    assert "Second page of the document." in result.text
    assert "Third page of the document." in result.text
    assert result.text.count("\n\n") >= 2


def test_extract_pdf_without_selectable_text():
    content = create_pdf([""])

    result = extract_document_text(content, "pdf")

    assert result.page_count == 1
    assert result.text == ""
    assert result.character_count == 0


def test_reject_encrypted_pdf():
    content = create_encrypted_pdf()

    with pytest.raises(
        DocumentExtractionError,
        match="Password-protected",
    ):
        extract_document_text(content, "pdf")


def test_reject_malformed_pdf():
    content = b"This is not a valid PDF document."

    with pytest.raises(DocumentExtractionError):
        extract_document_text(content, "pdf")


def test_extract_docx_paragraphs_and_tables():
    content = create_docx()

    result = extract_document_text(content, "docx")

    assert result.file_type == "docx"
    assert result.page_count is None

    assert "Knowlex AI document extraction test." in result.text
    assert "This is a second paragraph." in result.text
    assert "Product\tPrice" in result.text
    assert "Notebook\t$10" in result.text

    assert result.character_count == len(result.text)


def test_reject_malformed_docx():
    content = b"This is not a valid DOCX document."

    with pytest.raises(DocumentExtractionError):
        extract_document_text(content, "docx")


def test_extract_empty_docx():
    document = DocxDocument()

    buffer = BytesIO()
    document.save(buffer)

    result = extract_document_text(buffer.getvalue(), "docx")

    assert result.text == ""
    assert result.character_count == 0


def test_reject_empty_content():
    with pytest.raises(
        DocumentExtractionError,
        match="must not be empty",
    ):
        extract_document_text(b"", "txt")


def test_reject_non_bytes_content():
    with pytest.raises(
        DocumentExtractionError,
        match="must not be empty",
    ):
        extract_document_text("some text", "txt")


@pytest.mark.parametrize(
    "file_type",
    [
        "jpg",
        "png",
        "xlsx",
        "html",
        "",
    ],
)
def test_reject_unsupported_file_type(file_type):
    with pytest.raises(
        DocumentExtractionError,
        match="Unsupported file type",
    ):
        extract_document_text(b"some content", file_type)


def test_file_type_is_case_insensitive():
    result = extract_document_text(
        b"Knowlex AI",
        "TXT",
    )

    assert result.file_type == "txt"
    assert result.text == "Knowlex AI"
