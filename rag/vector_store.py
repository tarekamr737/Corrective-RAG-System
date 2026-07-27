"""A small persistent SQLite vector store kept inside the project data directory."""

from __future__ import annotations

import json
import math
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable

from .models import ChunkRecord, DocumentRecord, PreparedDocument


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left or not right:
        return -1.0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return -1.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


class LocalVectorStore:
    """SQLite-backed document metadata and embedding persistence.

    Embeddings are deliberately stored as JSON arrays. The corpus is local and small
    enough for exact cosine search, which keeps installation and deployment simple.
    """

    def __init__(self, database_path: Path):
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL UNIQUE,
                    file_type TEXT NOT NULL,
                    byte_size INTEGER NOT NULL,
                    checksum TEXT NOT NULL,
                    indexed_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    page INTEGER,
                    section TEXT,
                    text TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents(document_id) ON DELETE CASCADE,
                    UNIQUE(document_id, chunk_index)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
                """
            )

    def replace_document(self, document: PreparedDocument, embeddings: Iterable[list[float]]) -> DocumentRecord:
        vectors = list(embeddings)
        if len(vectors) != len(document.chunks):
            raise ValueError("Each chunk must have one embedding before it can be indexed.")
        if any(not vector for vector in vectors):
            raise ValueError("Empty embeddings cannot be stored.")

        document_id = str(uuid.uuid4())
        indexed_at = _utc_now()
        with self._lock, self._connect() as connection:
            connection.execute("DELETE FROM documents WHERE filename = ?", (document.filename,))
            connection.execute(
                """INSERT INTO documents
                (document_id, filename, file_type, byte_size, checksum, indexed_at, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    document_id,
                    document.filename,
                    document.file_type,
                    document.byte_size,
                    document.checksum,
                    indexed_at.isoformat(),
                    json.dumps(document.metadata),
                ),
            )
            connection.executemany(
                """INSERT INTO chunks
                (document_id, chunk_index, page, section, text, embedding_json, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        document_id,
                        chunk.chunk_index,
                        chunk.page,
                        chunk.section,
                        chunk.text,
                        json.dumps(vector),
                        json.dumps(chunk.metadata),
                    )
                    for chunk, vector in zip(document.chunks, vectors)
                ],
            )
        return DocumentRecord(
            document_id=document_id,
            filename=document.filename,
            file_type=document.file_type,
            byte_size=document.byte_size,
            checksum=document.checksum,
            chunk_count=len(document.chunks),
            indexed_at=indexed_at,
            metadata=document.metadata,
        )

    def list_documents(self) -> list[DocumentRecord]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """SELECT d.*, COUNT(c.chunk_id) AS chunk_count
                FROM documents d LEFT JOIN chunks c ON c.document_id = d.document_id
                GROUP BY d.document_id ORDER BY d.indexed_at DESC"""
            ).fetchall()
        return [
            DocumentRecord(
                document_id=row["document_id"],
                filename=row["filename"],
                file_type=row["file_type"],
                byte_size=row["byte_size"],
                checksum=row["checksum"],
                chunk_count=row["chunk_count"],
                indexed_at=datetime.fromisoformat(row["indexed_at"]),
                metadata=json.loads(row["metadata_json"]),
            )
            for row in rows
        ]

    def document_count(self) -> int:
        with self._lock, self._connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0])

    def delete_document(self, document_id: str) -> bool:
        with self._lock, self._connect() as connection:
            cursor = connection.execute("DELETE FROM documents WHERE document_id = ?", (document_id,))
            return cursor.rowcount > 0

    def retrieve(self, query_embedding: list[float], top_k: int) -> list[ChunkRecord]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """SELECT c.*, d.filename, d.file_type
                FROM chunks c JOIN documents d ON d.document_id = c.document_id"""
            ).fetchall()
        scored = [
            ChunkRecord(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                filename=row["filename"],
                file_type=row["file_type"],
                chunk_index=row["chunk_index"],
                text=row["text"],
                page=row["page"],
                section=row["section"],
                similarity=_cosine_similarity(query_embedding, json.loads(row["embedding_json"])),
                metadata=json.loads(row["metadata_json"]),
            )
            for row in rows
        ]
        return sorted(scored, key=lambda chunk: chunk.similarity, reverse=True)[:top_k]

