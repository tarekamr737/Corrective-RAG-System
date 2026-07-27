from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from rag.config import AppSettings
from rag.models import ChunkPayload, PreparedDocument
from rag.pipeline import CorrectiveRAGPipeline
from rag.vector_store import LocalVectorStore


class ControlledClient:
    """A deterministic OpenRouter substitute used to test RAG control flow."""

    configured = True
    settings = SimpleNamespace(chat_model="test/chat", embedding_model="test/embed")

    def __init__(self, accept: bool = True):
        self.accept = accept
        self.rewrite_calls = 0

    def embed_texts(self, texts, input_type: str):
        return [[1.0, 0.0] if "payload" in text.casefold() or "maximum" in text.casefold() else [0.0, 1.0] for text in texts]

    def chat(self, messages, temperature: float = 0.0, max_tokens: int = 1_200, response_format=None) -> str:
        system = messages[0]["content"]
        if "strict JSON" in system:
            candidate_json = messages[1]["content"].split("Candidate chunks:\n", 1)[1]
            candidates = json.loads(candidate_json)
            return json.dumps(
                {
                    "grades": [
                        {
                            "chunk_id": item["chunk_id"],
                            "relevant": self.accept,
                            "score": 0.93 if self.accept else 0.08,
                            "rationale": "Directly states the requested limit." if self.accept else "Does not support this question.",
                        }
                        for item in candidates
                    ]
                }
            )
        if "Rewrite retrieval queries" in system:
            self.rewrite_calls += 1
            return "maximum payload size for events ingest request"
        return "The maximum payload size is 10 MB. [guide.txt | chunk 1]"


class NonJsonGraderClient(ControlledClient):
    """Simulates a provider response that disregards the grader's JSON contract."""

    def chat(self, messages, temperature: float = 0.0, max_tokens: int = 1_200, response_format=None) -> str:
        if "strict JSON" in messages[0]["content"]:
            return "The selected evidence looks relevant."
        return super().chat(messages, temperature=temperature, max_tokens=max_tokens, response_format=response_format)


class MixedEvidenceClient(ControlledClient):
    """Returns one direct answer among otherwise irrelevant retrieved chunks."""

    def chat(self, messages, temperature: float = 0.0, max_tokens: int = 1_200, response_format=None) -> str:
        if "strict JSON" in messages[0]["content"]:
            candidate_json = messages[1]["content"].split("Candidate chunks:\n", 1)[1]
            candidates = json.loads(candidate_json)
            return json.dumps(
                {
                    "grades": [
                        {
                            "chunk_id": item["chunk_id"],
                            "relevant": index == 0,
                            "score": 0.92 if index == 0 else 0.05,
                            "rationale": "Directly states the answer." if index == 0 else "Unrelated context.",
                        }
                        for index, item in enumerate(candidates)
                    ]
                }
            )
        return super().chat(messages, temperature=temperature, max_tokens=max_tokens, response_format=response_format)


def indexed_store(tmp_path) -> LocalVectorStore:
    store = LocalVectorStore(tmp_path / "test.db")
    document = PreparedDocument(
        filename="guide.txt",
        file_type="TXT",
        byte_size=40,
        checksum="guide",
        chunks=[ChunkPayload("A single events ingest request has a maximum payload size of 10 MB.", 0, page=4, section="Limits")],
        metadata={"embedding_model": "test/embed"},
    )
    store.replace_document(document, [[1.0, 0.0]])
    return store


def mixed_evidence_store(tmp_path) -> LocalVectorStore:
    store = LocalVectorStore(tmp_path / "mixed.db")
    chunks = [
        ChunkPayload("The black box problem is the lack of interpretability in complex AI models.", 0, page=2, section="Black box"),
        *[
            ChunkPayload(f"Unrelated lecture material {index}.", index, page=index + 2, section="Other")
            for index in range(1, 6)
        ],
    ]
    document = PreparedDocument(
        filename="lecture.pdf",
        file_type="PDF",
        byte_size=400,
        checksum="mixed",
        chunks=chunks,
        metadata={"embedding_model": "test/embed"},
    )
    store.replace_document(document, [[1.0, 0.0] for _ in chunks])
    return store


def test_strong_query_returns_grounded_answer(tmp_path) -> None:
    pipeline = CorrectiveRAGPipeline(indexed_store(tmp_path), ControlledClient(accept=True), AppSettings(top_k=1, correction_limit=1))

    result = pipeline.ask("What is the maximum payload size?")

    assert result.answered
    assert result.context_quality >= 0.62
    assert result.accepted_chunks[0].chunk.filename == "guide.txt"
    assert "[guide.txt | chunk 1]" in result.answer


def test_one_strongly_verified_chunk_is_sufficient_despite_irrelevant_neighbours(tmp_path) -> None:
    pipeline = CorrectiveRAGPipeline(mixed_evidence_store(tmp_path), MixedEvidenceClient(), AppSettings(top_k=6, correction_limit=1))

    result = pipeline.ask("What is the black box problem in AI?")

    assert result.answered
    assert len(result.accepted_chunks) == 1
    assert result.context_quality == 0.92
    assert not result.correction_triggered


def test_weak_query_is_corrected_then_refused_when_evidence_stays_weak(tmp_path) -> None:
    api = ControlledClient(accept=False)
    pipeline = CorrectiveRAGPipeline(indexed_store(tmp_path), api, AppSettings(top_k=1, correction_limit=1))

    result = pipeline.ask("Tell me something unsupported")

    assert not result.answered
    assert result.correction_triggered
    assert result.rewritten_query == "maximum payload size for events ingest request"
    assert len(result.attempts) == 2
    assert api.rewrite_calls == 1


def test_irrelevant_query_never_generates_an_unsupported_answer(tmp_path) -> None:
    pipeline = CorrectiveRAGPipeline(indexed_store(tmp_path), ControlledClient(accept=False), AppSettings(top_k=1, correction_limit=0))

    result = pipeline.ask("Which restaurant is nearest?")

    assert not result.answered
    assert "can’t answer" in result.answer
    assert result.accepted_chunks == []


def test_malformed_grader_output_uses_direct_term_fallback(tmp_path) -> None:
    pipeline = CorrectiveRAGPipeline(indexed_store(tmp_path), NonJsonGraderClient(), AppSettings(top_k=1, correction_limit=0))

    result = pipeline.ask("What is the maximum payload size?")

    assert result.answered
    assert result.context_quality == 1.0
    assert result.accepted_chunks[0].rationale.startswith("Fallback relevance check matched")


def test_unanswerable_query_stops_when_the_knowledge_base_is_empty(tmp_path) -> None:
    pipeline = CorrectiveRAGPipeline(LocalVectorStore(tmp_path / "empty.db"), ControlledClient(), AppSettings())

    with pytest.raises(ValueError, match="Index at least one document"):
        pipeline.ask("What is the support policy?")


def test_embedding_model_change_requires_reindex(tmp_path) -> None:
    api = ControlledClient()
    api.settings = SimpleNamespace(chat_model="test/chat", embedding_model="test/new-embed")
    pipeline = CorrectiveRAGPipeline(indexed_store(tmp_path), api, AppSettings())

    with pytest.raises(ValueError, match="Re-index 1 document"):
        pipeline.ask("What is the maximum payload size?")
