
import statistics
import sys
import time
from io import BytesIO
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from docx import Document
from reportlab.pdfgen import canvas

from app.services.documents.extraction import extract_document_text


WARMUP_RUNS = 1
BENCHMARK_RUNS = 5

SAMPLE_TEXT = (
    "Knowlex AI is an enterprise document intelligence platform. "
    "It extracts, processes, and organizes information from documents. "
    "This benchmark measures local document text extraction performance. "
)


def create_txt() -> bytes:
    """Generate approximately 1 MB of UTF-8 text."""
    target_size = 1024 * 1024
    repetitions = (target_size // len(SAMPLE_TEXT.encode("utf-8"))) + 1
    return (SAMPLE_TEXT * repetitions).encode("utf-8")[:target_size]


def create_docx(paragraph_count: int = 2000) -> bytes:
    """Generate a DOCX containing multiple paragraphs."""
    document = Document()

    for index in range(paragraph_count):
        document.add_paragraph(
            f"Paragraph {index + 1}: {SAMPLE_TEXT}"
        )

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def create_pdf(page_count: int) -> bytes:
    """Generate a PDF containing selectable text."""
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)

    for page_number in range(1, page_count + 1):
        pdf.drawString(
            72,
            750,
            f"Page {page_number}: {SAMPLE_TEXT}",
        )

        for line_number in range(1, 31):
            pdf.drawString(
                72,
                730 - (line_number * 20),
                f"Line {line_number}: {SAMPLE_TEXT}",
            )

        pdf.showPage()

    pdf.save()
    return buffer.getvalue()


def benchmark(
    name: str,
    file_type: str,
    content: bytes,
) -> dict:
    """Measure extraction performance using repeated runs."""

    for _ in range(WARMUP_RUNS):
        extract_document_text(content, file_type)

    durations = []
    result = None

    for _ in range(BENCHMARK_RUNS):
        start = time.perf_counter()
        result = extract_document_text(content, file_type)
        durations.append(time.perf_counter() - start)

    median_seconds = statistics.median(durations)
    file_size_mb = len(content) / (1024 * 1024)

    throughput = (
        file_size_mb / median_seconds
        if median_seconds > 0
        else 0
    )

    return {
        "name": name,
        "size_kb": len(content) / 1024,
        "characters": result.character_count,
        "median_ms": median_seconds * 1000,
        "throughput_mbps": throughput,
    }


def main() -> None:
    print("=" * 88)
    print("KNOWLEX AI — DOCUMENT EXTRACTION BENCHMARK")
    print("=" * 88)

    print(f"Project root: {PROJECT_ROOT}")
    print(f"Warm-up runs: {WARMUP_RUNS}")
    print(f"Measured runs: {BENCHMARK_RUNS}")
    print()

    test_documents = [
        ("TXT - 1 MB", "txt", create_txt()),
        ("DOCX - 2000 paragraphs", "docx", create_docx()),
        ("PDF - 1 page", "pdf", create_pdf(1)),
        ("PDF - 10 pages", "pdf", create_pdf(10)),
        ("PDF - 50 pages", "pdf", create_pdf(50)),
    ]

    results = []

    for name, file_type, content in test_documents:
        print(f"Benchmarking: {name} ...")
        results.append(benchmark(name, file_type, content))

    print()
    print("=" * 112)
    print(
        f"{'Document':<27}"
        f"{'Size (KB)':>12}"
        f"{'Characters':>15}"
        f"{'Median (ms)':>15}"
        f"{'Throughput (MB/s)':>21}"
    )
    print("-" * 112)

    for result in results:
        print(
            f"{result['name']:<27}"
            f"{result['size_kb']:>12.2f}"
            f"{result['characters']:>15,}"
            f"{result['median_ms']:>15.2f}"
            f"{result['throughput_mbps']:>21.3f}"
        )

    print("=" * 112)
    print()
    print("Benchmark completed successfully.")
    print("Results are from locally generated synthetic documents.")
    print("They do not establish extraction accuracy on real-world documents.")


if __name__ == "__main__":
    main()
