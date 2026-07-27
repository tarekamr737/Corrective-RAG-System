# Corrective RAG System — Product Specification

## Product Summary
A Streamlit application that answers questions from uploaded documents, evaluates retrieved evidence, corrects weak retrieval, and generates responses only from verified context.

## Objective
Improve document-based question answering by detecting irrelevant retrieval, rewriting weak queries, re-retrieving better evidence, and refusing to answer when the documents do not provide sufficient support.

## Target Users
- Students and researchers
- Internal knowledge-base users
- Analysts and support teams
- Anyone querying private document collections

## Core Workflow
1. User uploads documents.
2. The system extracts, cleans, chunks, embeds, and indexes the content.
3. The user submits a question.
4. The system retrieves candidate chunks.
5. The LLM grades chunk relevance.
6. If context is weak, the query is rewritten and retrieval runs again.
7. Verified chunks are passed to the answer generator.
8. The system returns a grounded answer with sources or states that the question cannot be answered.

## Models
All model calls use OpenRouter.

- **Generation, grading, and query rewriting:** `nvidia/nemotron-3-ultra-550b-a55b:free`
- **Embeddings:** `nvidia/nemotron-3-embed-1b:free`

## Functional Requirements

### Document Management
- Upload PDF, DOCX, TXT, and CSV files.
- Extract and clean text.
- Split content into configurable overlapping chunks.
- Preserve file, page, section, and chunk metadata when available.
- Add, replace, inspect, and delete indexed documents.

### Retrieval
- Embed questions and retrieve top-ranked chunks.
- Allow configuration of top-k and similarity thresholds.
- Display retrieved chunks and similarity information.

### Corrective Retrieval
- Grade each retrieved chunk as relevant or irrelevant.
- Calculate context quality from grading results.
- Rewrite the query when evidence is insufficient.
- Re-run retrieval using the rewritten query.
- Limit correction attempts to prevent loops.

### Answer Generation
- Generate answers exclusively from verified chunks.
- Cite source files and chunk references.
- Avoid unsupported claims.
- Return a clear unanswered message when evidence remains insufficient.

### Observability
- Show the original and rewritten query.
- Show whether correction was triggered.
- Show retrieved, rejected, and accepted chunks.
- Show processing status, errors, and latency where practical.

## User Interface
The UI must be created using the **Impeccable skill**.

### Main Views
- **Knowledge Base:** upload, index, inspect, and delete documents.
- **Corrective RAG Chat:** ask questions and review answers with citations.
- **Pipeline Inspector:** inspect retrieval, grading, query rewriting, and verified context.
- **Settings:** configure chunking, retrieval, and correction limits.

### UX Principles
- Clear, trustworthy, and professional.
- Simple enough for non-technical users.
- Transparent about evidence and correction decisions.
- Responsive, accessible, and keyboard-friendly.
- Strong loading, empty, success, and failure states.

## Technical Architecture
- **Frontend and application:** Streamlit
- **LLM provider:** OpenRouter
- **Vector database:** local persistent vector store
- **Document loaders:** format-specific extraction modules
- **Pipeline:** ingestion → embedding → retrieval → grading → correction → verified generation

## Quality Rules
- No answer without verified evidence.
- Every factual answer must include sources.
- Weak retrieval must trigger correction before generation.
- Unanswerable questions must be rejected clearly.
- API errors and rate limits must not expose secrets or crash the app.

## Evaluation
Use **Chrome DevTools MCP** to evaluate:
- Desktop and mobile responsiveness
- Accessibility and keyboard navigation
- Console and network errors
- Loading and error states
- Performance and layout stability
- End-to-end document upload and question-answer workflows

## Success Criteria
- Relevant questions produce grounded answers with correct sources.
- Weak initial retrieval triggers successful query correction.
- Irrelevant and unsupported questions are not hallucinated.
- Users can inspect how the final context was selected.
- The deployed Streamlit app works reliably across common screen sizes.
