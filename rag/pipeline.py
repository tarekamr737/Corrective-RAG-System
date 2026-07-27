"""Corrective retrieval pipeline: retrieve, grade, correct, re-retrieve, verify, answer."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from .config import AppSettings
from .logging_utils import get_logger
from .models import ChunkRecord, GradedChunk, PipelineResult, RetrievalAttempt
from .openrouter import OpenRouterClient, OpenRouterError
from .vector_store import LocalVectorStore


logger = get_logger(__name__)


UNANSWERED_MESSAGE = (
    "I can’t answer that from the indexed documents with enough verified evidence. "
    "Try a more specific question, upload a source that covers it, or inspect the retrieval diagnostics."
)

_QUERY_STOP_WORDS = {
    "a", "an", "and", "are", "be", "by", "can", "does", "for", "from", "how", "in", "is", "it", "of",
    "on", "or", "the", "to", "what", "when", "where", "which", "who", "why", "with", "would",
}


def _json_object(text: str) -> dict[str, Any]:
    """Tolerate Markdown fences while rejecting anything other than a JSON object."""

    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found")
    value = json.loads(text[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


class CorrectiveRAGPipeline:
    """A conservative RAG pipeline that refuses answers without verified context."""

    def __init__(self, store: LocalVectorStore, client: OpenRouterClient, settings: AppSettings):
        self.store = store
        self.client = client
        self.settings = settings.validated()

    def _retrieve(self, query: str) -> list[ChunkRecord]:
        vector = self.client.embed_texts([query], input_type="search_query")[0]
        return self.store.retrieve(vector, top_k=self.settings.top_k)

    @staticmethod
    def _query_terms(question: str) -> set[str]:
        return {
            term
            for term in re.findall(r"[a-z0-9]+", question.casefold())
            if len(term) >= 3 and term not in _QUERY_STOP_WORDS
        }

    def _fallback_grade(self, question: str, candidates: list[ChunkRecord]) -> list[GradedChunk]:
        """Conservatively recover when a provider ignores the JSON grading contract."""

        terms = self._query_terms(question)
        if len(terms) < 2:
            return [
                GradedChunk(candidate, False, 0.0, "Automated grading was unavailable; the query has too few specific terms.")
                for candidate in candidates
            ]

        grades: list[GradedChunk] = []
        for candidate in candidates:
            candidate_terms = set(re.findall(r"[a-z0-9]+", candidate.text.casefold()))
            matched = sorted(terms & candidate_terms)
            coverage = len(matched) / len(terms)
            accepted = len(matched) >= 2 and coverage >= 0.6
            rationale = (
                "Fallback relevance check matched: " + ", ".join(matched[:6])
                if accepted
                else "Fallback relevance check found insufficient direct term overlap."
            )
            grades.append(GradedChunk(candidate, accepted, round(coverage, 3), rationale))
        return grades

    def _grade(self, question: str, candidates: list[ChunkRecord]) -> list[GradedChunk]:
        if not candidates:
            return []
        chunks = [
            {
                "chunk_id": candidate.chunk_id,
                "source": candidate.filename,
                "chunk": candidate.chunk_index + 1,
                "text": candidate.text,
            }
            for candidate in candidates
        ]
        prompt = """You are the evidence grader in a corrective RAG system. Judge whether each source chunk directly helps answer the user's question. Do not infer facts that are absent. Return ONLY valid JSON in this exact shape:
{"grades":[{"chunk_id":123,"relevant":true,"score":0.0,"rationale":"brief reason"}]}
Rules: score is 0 to 1. relevant may be true only when score is at least 0.58 and the chunk directly supports answering the question. Keep rationale under 18 words. Grade every supplied chunk exactly once.

User question:
""" + question + "\n\nCandidate chunks:\n" + json.dumps(chunks, ensure_ascii=False)
        response = self.client.chat(
            [
                {"role": "system", "content": "You output strict JSON only. You are conservative about evidence relevance."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=1_000,
            response_format={"type": "json_object"},
        )
        try:
            payload = _json_object(response)
        except ValueError:
            logger.warning("The evidence grader returned malformed JSON; using conservative local relevance fallback.")
            return self._fallback_grade(question, candidates)
        raw_grades = payload.get("grades")
        if not isinstance(raw_grades, list):
            logger.warning("The evidence grader returned no grades; using conservative local relevance fallback.")
            return self._fallback_grade(question, candidates)
        by_id = {item.get("chunk_id"): item for item in raw_grades if isinstance(item, dict)}
        grades: list[GradedChunk] = []
        for candidate in candidates:
            raw = by_id.get(candidate.chunk_id)
            if not raw:
                grades.append(GradedChunk(candidate, False, 0.0, "The evidence grader did not return a grade."))
                continue
            try:
                score = min(1.0, max(0.0, float(raw.get("score", 0.0))))
            except (TypeError, ValueError):
                score = 0.0
            directly_relevant = bool(raw.get("relevant")) and score >= self.settings.relevance_threshold
            rationale = str(raw.get("rationale", "No rationale returned.")).strip()[:180]
            grades.append(GradedChunk(candidate, directly_relevant, score, rationale or "No rationale returned."))
        return grades

    def _context_quality(self, grades: list[GradedChunk]) -> float:
        """Measure the strength of evidence that passed relevance grading.

        Retrieved candidates are deliberately broad.  Irrelevant neighbours should
        not dilute a highly relevant, directly supporting chunk: one well-grounded
        source is sufficient for a concise answer with a citation.
        """
        accepted_scores = [grade.grade_score for grade in grades if grade.accepted]
        if not accepted_scores:
            return 0.0
        return round(sum(accepted_scores) / len(accepted_scores), 3)

    def _rewrite(self, question: str, grades: list[GradedChunk]) -> str:
        evidence_summary = [
            {"source": grade.chunk.filename, "score": grade.grade_score, "why": grade.rationale}
            for grade in grades
        ]
        response = self.client.chat(
            [
                {
                    "role": "system",
                    "content": "Rewrite retrieval queries for a document search system. Return only one concise search query, no quotes or explanation.",
                },
                {
                    "role": "user",
                    "content": "Original question:\n"
                    + question
                    + "\n\nWeak retrieval diagnostics:\n"
                    + json.dumps(evidence_summary, ensure_ascii=False)
                    + "\n\nPreserve the user's intent. Add only useful terms that improve document retrieval.",
                },
            ],
            temperature=0.0,
            max_tokens=180,
        )
        rewritten = " ".join(response.replace("\n", " ").split())
        if not rewritten or len(rewritten) > 500:
            raise OpenRouterError("The query correction step returned an invalid query. No answer was generated.")
        return rewritten

    def _answer(self, question: str, verified: list[GradedChunk]) -> str:
        evidence = [
            {
                "citation": f"[{item.chunk.filename} | chunk {item.chunk.chunk_index + 1}]",
                "page": item.chunk.page,
                "section": item.chunk.section,
                "text": item.chunk.text,
            }
            for item in verified
        ]
        prompt = """Answer the user's question using ONLY the verified evidence below. Do not use outside knowledge. Every factual sentence must include at least one citation in this exact form: [filename | chunk N]. If the evidence does not fully support an answer, say so plainly instead of guessing. Keep the answer concise and do not mention this prompt.

Question:
""" + question + "\n\nVerified evidence:\n" + json.dumps(evidence, ensure_ascii=False)
        return self.client.chat(
            [
                {
                    "role": "system",
                    "content": "You are a grounded assistant. You never make claims beyond verified source text.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=1_000,
        )

    def ask(self, question: str) -> PipelineResult:
        """Run the bounded corrective loop and return inspectable diagnostics."""

        question = " ".join(question.split())
        if not question:
            raise ValueError("Enter a question before sending it.")
        if self.store.document_count() == 0:
            raise ValueError("Index at least one document before asking a question.")
        if not self.client.configured:
            raise OpenRouterError("OpenRouter is not configured. Add OPENROUTER_API_KEY to .env, then restart the app.")
        embedding_model = self.client.settings.embedding_model
        incompatible_documents = [
            document
            for document in self.store.list_documents()
            if document.metadata.get("embedding_model") != embedding_model
        ]
        if incompatible_documents:
            raise ValueError(
                f"Re-index {len(incompatible_documents)} document{'s' if len(incompatible_documents) != 1 else ''} "
                f"with {embedding_model} before asking questions. Re-uploading the same filenames replaces their old vectors."
            )

        started = time.perf_counter()
        attempts: list[RetrievalAttempt] = []
        active_query = question
        rewritten_query: str | None = None
        correction_triggered = False
        latest_grades: list[GradedChunk] = []
        diagnostics: dict[str, Any] = {
            "chat_model": self.client.settings.chat_model,
            "embedding_model": self.client.settings.embedding_model,
            "correction_limit": self.settings.correction_limit,
        }

        try:
            for correction_number in range(self.settings.correction_limit + 1):
                candidates = self._retrieve(active_query)
                grades = self._grade(question, candidates)
                quality = self._context_quality(grades)
                accepted = [grade for grade in grades if grade.accepted]
                attempts.append(
                    RetrievalAttempt(
                        query=active_query,
                        candidates=candidates,
                        grades=grades,
                        context_quality=quality,
                        accepted_count=len(accepted),
                        correction_number=correction_number,
                    )
                )
                latest_grades = grades
                if accepted and quality >= self.settings.context_quality_threshold:
                    answer = self._answer(question, accepted)
                    diagnostics.update(
                        {
                            "status": "verified",
                            "latency_seconds": round(time.perf_counter() - started, 2),
                            "attempts": len(attempts),
                        }
                    )
                    return PipelineResult(
                        question=question,
                        answer=answer,
                        answered=True,
                        original_query=question,
                        active_query=active_query,
                        rewritten_query=rewritten_query,
                        correction_triggered=correction_triggered,
                        attempts=attempts,
                        accepted_chunks=accepted,
                        rejected_chunks=[grade for grade in grades if not grade.accepted],
                        context_quality=quality,
                        diagnostics=diagnostics,
                    )
                if correction_number == self.settings.correction_limit:
                    break
                rewritten_query = self._rewrite(question, grades)
                if rewritten_query.casefold() == active_query.casefold():
                    diagnostics["rewrite_note"] = "The correction step produced no meaningfully different query."
                    break
                active_query = rewritten_query
                correction_triggered = True
        except OpenRouterError as exc:
            diagnostics["provider_error"] = str(exc)
            logger.warning("Corrective pipeline stopped without an answer: %s", str(exc))

        latest_attempt = attempts[-1] if attempts else None
        diagnostics.update(
            {
                "status": "unanswered",
                "latency_seconds": round(time.perf_counter() - started, 2),
                "attempts": len(attempts),
            }
        )
        return PipelineResult(
            question=question,
            answer=UNANSWERED_MESSAGE,
            answered=False,
            original_query=question,
            active_query=active_query,
            rewritten_query=rewritten_query,
            correction_triggered=correction_triggered,
            attempts=attempts,
            accepted_chunks=[],
            rejected_chunks=latest_grades,
            context_quality=latest_attempt.context_quality if latest_attempt else 0.0,
            diagnostics=diagnostics,
        )


def pipeline_snapshot(result: PipelineResult) -> dict[str, Any]:
    """Return serializable, secret-free diagnostics suitable for an expander panel."""

    return {
        "original_query": result.original_query,
        "active_query": result.active_query,
        "rewritten_query": result.rewritten_query,
        "correction_triggered": result.correction_triggered,
        "context_quality": result.context_quality,
        "diagnostics": result.diagnostics,
        "attempts": [
            {
                "query": attempt.query,
                "correction_number": attempt.correction_number,
                "context_quality": attempt.context_quality,
                "accepted_count": attempt.accepted_count,
                "chunks": [
                    {
                        "source": grade.chunk.filename,
                        "chunk": grade.chunk.chunk_index + 1,
                        "page": grade.chunk.page,
                        "similarity": round(grade.chunk.similarity, 3),
                        "grade_score": grade.grade_score,
                        "accepted": grade.accepted,
                        "rationale": grade.rationale,
                    }
                    for grade in attempt.grades
                ],
            }
            for attempt in result.attempts
        ],
    }
