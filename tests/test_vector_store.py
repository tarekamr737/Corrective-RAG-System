from __future__ import annotations

from rag.models import ChunkPayload, PreparedDocument
from rag.vector_store import LocalVectorStore


def sample_document(filename: str = "guide.txt") -> PreparedDocument:
    return PreparedDocument(
        filename=filename,
        file_type="TXT",
        byte_size=100,
        checksum="checksum",
        chunks=[
            ChunkPayload("Payload requests are limited to 10 MB.", 0, page=3, section="Limits"),
            ChunkPayload("Deployments require approval before release.", 1, page=7, section="Deployments"),
        ],
    )


def test_persistent_index_replaces_same_filename_and_retrieves(tmp_path) -> None:
    store = LocalVectorStore(tmp_path / "evidence.db")
    first = store.replace_document(sample_document(), [[1.0, 0.0], [0.0, 1.0]])

    results = store.retrieve([0.9, 0.1], top_k=2)

    assert results[0].filename == "guide.txt"
    assert results[0].chunk_index == 0
    assert results[0].page == 3
    assert results[0].similarity > results[1].similarity

    replacement = store.replace_document(sample_document(), [[0.0, 1.0], [1.0, 0.0]])

    assert store.document_count() == 1
    assert first.document_id != replacement.document_id
    assert store.retrieve([1.0, 0.0], top_k=1)[0].chunk_index == 1
    assert store.delete_document(replacement.document_id)
    assert store.document_count() == 0

