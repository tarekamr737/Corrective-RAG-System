"""Document extraction, cleaning, chunking, and metadata preservation."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
from collections.abc import Iterable

from docx import Document
from pypdf import PdfReader

from .models import ChunkPayload, PreparedDocument, SourceText


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv"}


class IngestionError(ValueError):
    """A user-safe error raised for unsupported or unreadable documents."""


def extension_for(filename: str) -> str:
    return "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def extract_document(filename: str, data: bytes) -> list[SourceText]:
    """Extract text while retaining page or row references where available."""

    extension = extension_for(filename)
    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(item.upper() for item in SUPPORTED_EXTENSIONS))
        raise IngestionError(f"{filename} is not supported. Upload {allowed} files.")
    if not data:
        raise IngestionError(f"{filename} is empty. Upload a file with readable text.")

    try:
        if extension == ".pdf":
            reader = PdfReader(io.BytesIO(data))
            return [
                SourceText(text=page.extract_text() or "", page=index + 1)
                for index, page in enumerate(reader.pages)
            ]

        if extension == ".docx":
            document = Document(io.BytesIO(data))
            parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            for table_index, table in enumerate(document.tables, start=1):
                for row_index, row in enumerate(table.rows, start=1):
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        parts.append(f"Table {table_index}, row {row_index}: " + " | ".join(cells))
            return [SourceText(text="\n\n".join(parts), section="Document")]

        if extension == ".csv":
            decoded = data.decode("utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(decoded))
            if not reader.fieldnames:
                raise IngestionError(f"{filename} needs a header row before it can be indexed.")
            rows: list[SourceText] = []
            for row_number, row in enumerate(reader, start=2):
                values = [f"{key}: {value.strip()}" for key, value in row.items() if key and value and value.strip()]
                if values:
                    rows.append(SourceText(text=" | ".join(values), section=f"Row {row_number}"))
            return rows

        decoded = data.decode("utf-8-sig", errors="replace")
        return [SourceText(text=decoded, section="Text")]
    except IngestionError:
        raise
    except Exception as exc:  # Parser exceptions vary between library versions.
        raise IngestionError(f"We could not read {filename}. Confirm the file is not corrupted or password-protected.") from exc


def normalize_text(text: str) -> str:
    """Remove control noise, repeated lines, and excess whitespace without changing facts."""

    text = unicodedata.normalize("NFKC", text).replace("\x00", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\t\f\v]+", " ", text)
    clean_lines: list[str] = []
    seen_short_lines: set[str] = set()
    for raw_line in text.split("\n"):
        line = re.sub(r" +", " ", raw_line).strip()
        if not line:
            if clean_lines and clean_lines[-1] != "":
                clean_lines.append("")
            continue
        fingerprint = line.casefold()
        if len(line) <= 100 and fingerprint in seen_short_lines:
            continue
        if len(line) <= 100:
            seen_short_lines.add(fingerprint)
        clean_lines.append(line)
    normalized = "\n".join(clean_lines).strip()
    return re.sub(r"\n{3,}", "\n\n", normalized)


def chunk_sources(sources: Iterable[SourceText], chunk_size: int, chunk_overlap: int) -> list[ChunkPayload]:
    """Create overlapping word chunks and retain the source page or section."""

    if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("Chunk size must be positive and overlap must be smaller than size.")

    chunks: list[ChunkPayload] = []
    seen_chunks: set[str] = set()
    chunk_index = 0
    step = chunk_size - chunk_overlap
    for source in sources:
        normalized = normalize_text(source.text)
        if not normalized:
            continue
        words = normalized.split()
        for start in range(0, len(words), step):
            part = " ".join(words[start : start + chunk_size]).strip()
            if not part:
                continue
            fingerprint = re.sub(r"\W+", "", part.casefold())
            if not fingerprint or fingerprint in seen_chunks:
                continue
            seen_chunks.add(fingerprint)
            chunks.append(
                ChunkPayload(
                    text=part,
                    chunk_index=chunk_index,
                    page=source.page,
                    section=source.section,
                    metadata={"word_start": start, "word_count": len(part.split())},
                )
            )
            chunk_index += 1
            if start + chunk_size >= len(words):
                break
    return chunks


def prepare_document(filename: str, data: bytes, chunk_size: int, chunk_overlap: int) -> PreparedDocument:
    """Build a normalized, chunked document that is ready for embedding."""

    sources = extract_document(filename, data)
    chunks = chunk_sources(sources, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    if not chunks:
        raise IngestionError(f"{filename} did not contain readable text after cleaning.")
    extension = extension_for(filename)
    return PreparedDocument(
        filename=filename,
        file_type=extension.removeprefix(".").upper(),
        byte_size=len(data),
        checksum=hashlib.sha256(data).hexdigest(),
        chunks=chunks,
        metadata={"source_units": len(sources), "source_pages": sum(1 for source in sources if source.page is not None)},
    )
