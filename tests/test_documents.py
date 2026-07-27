from __future__ import annotations

import io

from docx import Document

from rag.documents import chunk_sources, extract_document, normalize_text, prepare_document
from rag.models import SourceText


def test_txt_extraction_cleaning_and_chunking() -> None:
    prepared = prepare_document("notes.txt", b"Heading\n\nHeading\n\nUseful\t evidence about payload limits.", 120, 20)

    assert prepared.file_type == "TXT"
    assert prepared.chunks
    assert "Useful evidence" in prepared.chunks[0].text
    assert "Heading Heading" not in prepared.chunks[0].text


def test_csv_extraction_preserves_row_reference() -> None:
    sources = extract_document("inventory.csv", b"service,limit\nevents,10 MB\n")

    assert sources == [SourceText(text="service: events | limit: 10 MB", section="Row 2")]


def test_docx_extraction_reads_paragraphs_and_tables() -> None:
    document = Document()
    document.add_paragraph("The request limit is 10 MB.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Endpoint"
    table.rows[0].cells[1].text = "POST /events"
    output = io.BytesIO()
    document.save(output)

    prepared = prepare_document("guide.docx", output.getvalue(), 120, 20)

    assert prepared.file_type == "DOCX"
    assert "request limit is 10 MB" in prepared.chunks[0].text
    assert "Table 1, row 1" in prepared.chunks[0].text


def _minimal_text_pdf(text: str) -> bytes:
    """Create a tiny real PDF fixture without adding a PDF-generation dependency."""

    escaped_text = text.replace("(", "\\(").replace(")", "\\)")
    content = f"BT /F1 12 Tf 72 720 Td ({escaped_text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, value in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + value + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    output.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:]))
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(output)


def test_pdf_extraction_reads_a_real_pdf_and_retains_page_number() -> None:
    prepared = prepare_document("reference.pdf", _minimal_text_pdf("Payload limit is 10 MB."), 120, 20)

    assert prepared.file_type == "PDF"
    assert prepared.chunks[0].page == 1
    assert "Payload limit is 10 MB" in prepared.chunks[0].text


def test_chunking_overlaps_and_deduplicates() -> None:
    words = " ".join(f"word{index}" for index in range(12))
    chunks = chunk_sources([SourceText(words, page=1)], chunk_size=6, chunk_overlap=2)

    assert len(chunks) == 3
    assert chunks[0].text.split()[-2:] == chunks[1].text.split()[:2]
    assert normalize_text("one\n\none\n\n\t two") == "one\n\ntwo"
