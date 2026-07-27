"""Typed records exchanged by ingestion, retrieval, and the Streamlit UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class SourceText:
    text: str
    page: int | None = None
    section: str | None = None


@dataclass(frozen=True)
class ChunkPayload:
    text: str
    chunk_index: int
    page: int | None
    section: str | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PreparedDocument:
    filename: str
    file_type: str
    byte_size: int
    checksum: str
    chunks: list[ChunkPayload]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DocumentRecord:
    document_id: str
    filename: str
    file_type: str
    byte_size: int
    checksum: str
    chunk_count: int
    indexed_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChunkRecord:
    chunk_id: int
    document_id: str
    filename: str
    file_type: str
    chunk_index: int
    text: str
    page: int | None
    section: str | None
    similarity: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GradedChunk:
    chunk: ChunkRecord
    relevant: bool
    grade_score: float
    rationale: str

    @property
    def accepted(self) -> bool:
        return self.relevant


@dataclass(frozen=True)
class RetrievalAttempt:
    query: str
    candidates: list[ChunkRecord]
    grades: list[GradedChunk]
    context_quality: float
    accepted_count: int
    correction_number: int


@dataclass(frozen=True)
class PipelineResult:
    question: str
    answer: str
    answered: bool
    original_query: str
    active_query: str
    rewritten_query: str | None
    correction_triggered: bool
    attempts: list[RetrievalAttempt]
    accepted_chunks: list[GradedChunk]
    rejected_chunks: list[GradedChunk]
    context_quality: float
    diagnostics: dict[str, Any] = field(default_factory=dict)

