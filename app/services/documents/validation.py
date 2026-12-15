
from io import BytesIO
from pathlib import PurePath
from zipfile import BadZipFile, ZipFile
from xml.etree import ElementTree

MAX_DOCX_ENTRIES = 1000
MAX_DOCX_UNCOMPRESSED_SIZE = 50 * 1024 * 1024
MAX_DOCX_COMPRESSION_RATIO = 100


class DocumentValidationError(ValueError):
    """Raised when an uploaded document fails validation."""


ALLOWED_MIME_TYPES = {
    ".pdf": {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    },
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".txt": {
        "text/plain",
        "application/octet-stream",
    },
}


def validate_document(
    filename: str,
    content_type: str | None,
    content: bytes,
    max_size_bytes: int,
) -> str:
    """
    Validate an uploaded document.

    Returns the normalized file extension: pdf, docx, or txt.
    Raises DocumentValidationError when validation fails.
    """

    if not filename or not filename.strip():
        raise DocumentValidationError("Filename is required.")

    extension = PurePath(filename).suffix.lower()

    if extension not in ALLOWED_MIME_TYPES:
        raise DocumentValidationError(
            "Unsupported file type. Only PDF, DOCX, and TXT are allowed."
        )

    if not content:
        raise DocumentValidationError("Empty files are not allowed.")

    if len(content) > max_size_bytes:
        raise DocumentValidationError(
            f"File exceeds the maximum allowed size of {max_size_bytes} bytes."
        )

    normalized_mime = (content_type or "").split(";")[0].strip().lower()

    if normalized_mime and normalized_mime not in ALLOWED_MIME_TYPES[extension]:
        raise DocumentValidationError(
            "The uploaded file's MIME type does not match its extension."
        )

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentValidationError("Invalid PDF file signature.")

    elif extension == ".docx":
        _validate_docx(content)

    elif extension == ".txt":
        _validate_txt(content)

    return extension.lstrip(".")


def _validate_txt(content: bytes) -> None:
    if b"\x00" in content:
        raise DocumentValidationError(
            "Text files must not contain null bytes."
        )

    try:
        content.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise DocumentValidationError(
            "Text files must use valid UTF-8 encoding."
        ) from exc


def _validate_docx(content: bytes) -> None:
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()

            if len(entries) > MAX_DOCX_ENTRIES:
                raise DocumentValidationError(
                    "DOCX archive contains too many files."
                )

            total_uncompressed_size = sum(
                entry.file_size for entry in entries
            )

            if total_uncompressed_size > MAX_DOCX_UNCOMPRESSED_SIZE:
                raise DocumentValidationError(
                    "DOCX archive expands beyond the permitted size."
                )

            for entry in entries:
                if entry.flag_bits & 0x1:
                    raise DocumentValidationError(
                        "Encrypted DOCX archives are not supported."
                    )

                if entry.file_size > 0:
                    if entry.compress_size == 0:
                        raise DocumentValidationError(
                            "Invalid DOCX compression metadata."
                        )

                    ratio = entry.file_size / entry.compress_size

                    if ratio > MAX_DOCX_COMPRESSION_RATIO:
                        raise DocumentValidationError(
                            "DOCX archive has an unsafe compression ratio."
                        )

            required_files = {
                "[Content_Types].xml",
                "word/document.xml",
            }

            archive_names = set(archive.namelist())

            if not required_files.issubset(archive_names):
                raise DocumentValidationError(
                    "DOCX archive is missing required document components."
                )

            document_xml = archive.read("word/document.xml")
            ElementTree.fromstring(document_xml)

    except DocumentValidationError:
        raise
    except (BadZipFile, OSError, KeyError, ElementTree.ParseError) as exc:
        raise DocumentValidationError(
            "Invalid or corrupted DOCX file."
        ) from exc
