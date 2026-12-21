
from io import BytesIO

from docx import Document as DocxDocument
from reportlab.pdfgen import canvas

from app.services.documents.extraction import extract_document_text


def create_structured_docx() -> bytes:
    """Create a DOCX with headings, paragraphs, Unicode, and a table."""
    document = DocxDocument()

    document.add_heading("Knowlex AI Quality Test", level=1)
    document.add_paragraph("First paragraph of the document.")
    document.add_paragraph("Unicode validation: café, naïve, résumé, 東京.")

    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Product"
    table.cell(0, 1).text = "Price"
    table.cell(1, 0).text = "Notebook"
    table.cell(1, 1).text = "$10"

    document.add_paragraph("Final paragraph after the table.")

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def create_multipage_pdf() -> bytes:
    """Create a two-page PDF with selectable text."""
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)

    pdf.drawString(72, 750, "First PDF page content.")
    pdf.showPage()

    pdf.drawString(72, 750, "Second PDF page content.")
    pdf.showPage()

    pdf.save()

    return buffer.getvalue()


def create_image_only_pdf() -> bytes:
    """Create a blank PDF page with no selectable text."""
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)

    pdf.showPage()
    pdf.save()

    return buffer.getvalue()


def test_docx_preserves_heading_and_paragraph_order():
    result = extract_document_text(
        create_structured_docx(),
        "docx",
    )

    heading_position = result.text.index("Knowlex AI Quality Test")
    first_paragraph_position = result.text.index(
        "First paragraph of the document."
    )
    final_paragraph_position = result.text.index(
        "Final paragraph after the table."
    )

    assert heading_position < first_paragraph_position
    assert first_paragraph_position < final_paragraph_position


def test_docx_extracts_table_contents():
    result = extract_document_text(
        create_structured_docx(),
        "docx",
    )

    assert "Product" in result.text
    assert "Price" in result.text
    assert "Notebook" in result.text
    assert "$10" in result.text
    assert "Product\tPrice" in result.text
    assert "Notebook\t$10" in result.text


def test_docx_preserves_unicode_characters():
    result = extract_document_text(
        create_structured_docx(),
        "docx",
    )

    assert "café" in result.text
    assert "naïve" in result.text
    assert "résumé" in result.text
    assert "東京" in result.text


def test_docx_extracts_heading_text():
    result = extract_document_text(
        create_structured_docx(),
        "docx",
    )

    assert "Knowlex AI Quality Test" in result.text


def test_pdf_preserves_page_count_and_page_content():
    result = extract_document_text(
        create_multipage_pdf(),
        "pdf",
    )

    assert result.page_count == 2
    assert "First PDF page content." in result.text
    assert "Second PDF page content." in result.text


def test_pdf_preserves_page_boundaries():
    result = extract_document_text(
        create_multipage_pdf(),
        "pdf",
    )

    assert "First PDF page content.\n\nSecond PDF page content." in result.text


def test_image_only_pdf_has_no_selectable_text():
    result = extract_document_text(
        create_image_only_pdf(),
        "pdf",
    )

    assert result.page_count == 1
    assert result.text == ""
    assert result.character_count == 0
