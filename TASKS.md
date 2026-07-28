# Corrective RAG System — Tasks

## 1. Project Setup
- [x] Create the Streamlit project structure.
- [x] Configure environment variables and `.env.example`.
- [x] Add OpenRouter API integration.
- [x] Use:
  - LLM: `google/gemma-4-26b-a4b-it:free`
  - Embeddings: `nvidia/llama-nemotron-embed-vl-1b-v2:free`

## 2. Document Ingestion
- [x] Support PDF, DOCX, TXT, and CSV uploads.
- [x] Extract and normalize document text.
- [x] Remove empty, duplicated, and noisy content.
- [x] Split text into overlapping chunks.
- [x] Store document and chunk metadata.

## 3. Vector Knowledge Base
- [x] Generate embeddings through OpenRouter.
- [x] Store embeddings in a local vector database.
- [x] Support indexing, replacement, and deletion.
- [x] Add similarity-based retrieval.

## 4. Corrective RAG Pipeline
- [x] Retrieve the top relevant chunks.
- [x] Grade each chunk for relevance.
- [x] Calculate an overall context-quality score.
- [x] Accept strong context for answer generation.
- [x] Rewrite weak queries using the LLM.
- [x] Re-retrieve using the rewritten query.
- [x] Stop after a configurable correction limit.
- [x] Generate answers from verified context only.
- [x] Return an unanswered response when evidence is insufficient.

## 5. Sources and Transparency
- [x] Show source file names and chunk references.
- [x] Display retrieved and accepted evidence.
- [x] Show whether query correction was triggered.
- [x] Include retrieval and correction diagnostics.

## 6. Streamlit UI
- [x] Build the UI using the Impeccable skill.
- [x] Create document-management and chat views.
- [x] Add upload, indexing, progress, and error states.
- [x] Add expandable source and pipeline-inspection panels.
- [x] Make the interface responsive and accessible.

## 7. Testing and Evaluation
- [x] Test ingestion and chunking for every file type.
- [x] Test strong, weak, irrelevant, and unanswerable queries.
- [x] Measure retrieval relevance and answer groundedness (live Lecture 1 evaluation: 2/2 retrieved chunks accepted, 0.96 context quality, cited answer).
- [x] Verify that unsupported answers are rejected.
- [x] Evaluate the UI using Chrome DevTools MCP.
- [x] Validate Gemma through Chrome DevTools with supported, corrected, and unsupported questions (grounded answers cited `Lec 5.pdf` and `Lecture Notes 3_LSTM.pdf`; the unsupported tuition query was safely refused).
- [x] Check responsiveness, accessibility, console errors, and performance.

## 8. Deployment
- [x] Add logging and safe error handling.
- [x] Add setup and usage documentation.
- [x] Add dependency and configuration files.
- [x] Add a GitHub Actions test workflow.
- [x] Audit tracked files, ignored secrets, dependencies, tests, and fresh-clone setup for GitHub publication.
- [x] Polish the README for professional GitHub presentation and onboarding.
- [*] Deploy the Streamlit application.
- [*] Run a final production smoke test.
