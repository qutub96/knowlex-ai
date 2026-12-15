
from io import BytesIO
from zipfile import ZipFile

import pytest

from app.services.documents.validation import (
    DocumentValidationError,
    validate_document,
)


MAX_SIZE = 10 * 1024 * 1024


def create_valid_docx() -> bytes:
    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/'
            'package/2006/content-types"></Types>',
        )

        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/'
            'wordprocessingml/2006/main"><w:body/></w:document>',
        )

    return buffer.getvalue()


def test_valid_pdf():
    result = validate_document(
        "report.pdf",
        "application/pdf",
        b"%PDF-1.7\nsample PDF content",
        MAX_SIZE,
    )

    assert result == "pdf"


def test_valid_docx():
    result = validate_document(
        "report.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        create_valid_docx(),
        MAX_SIZE,
    )

    assert result == "docx"


def test_valid_txt():
    result = validate_document(
        "notes.txt",
        "text/plain",
        "Knowlex AI document test.".encode("utf-8"),
        MAX_SIZE,
    )

    assert result == "txt"


def test_reject_unsupported_extension():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "program.exe",
            "application/octet-stream",
            b"content",
            MAX_SIZE,
        )


def test_reject_empty_file():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "empty.txt",
            "text/plain",
            b"",
            MAX_SIZE,
        )


def test_reject_file_above_size_limit():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "large.txt",
            "text/plain",
            b"A" * 101,
            100,
        )


def test_reject_mismatched_mime_type():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "report.pdf",
            "text/plain",
            b"%PDF-1.7\nsample",
            MAX_SIZE,
        )


def test_reject_invalid_pdf_signature():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "report.pdf",
            "application/pdf",
            b"This is not a PDF",
            MAX_SIZE,
        )


def test_reject_invalid_docx_archive():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "report.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"This is not a DOCX archive",
            MAX_SIZE,
        )


def test_reject_docx_missing_required_components():
    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr("random.txt", "not a document")

    with pytest.raises(DocumentValidationError):
        validate_document(
            "report.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            buffer.getvalue(),
            MAX_SIZE,
        )


def test_reject_invalid_utf8_text():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "notes.txt",
            "text/plain",
            b"\xff\xfe\xfa",
            MAX_SIZE,
        )


def test_reject_null_bytes_in_text():
    with pytest.raises(DocumentValidationError):
        validate_document(
            "notes.txt",
            "text/plain",
            b"Hello\x00World",
            MAX_SIZE,
        )
