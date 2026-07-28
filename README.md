# Evidence Desk

Evidence Desk is a Streamlit corrective RAG application for answering questions from private documents. It retrieves local document chunks, asks an LLM to grade their relevance, corrects weak queries once, and only generates an answer when the remaining context is verified.

## What it does

- Uploads PDF, DOCX, TXT, and CSV files.
- Cleans noisy text, removes repeated short content, preserves page, section, and CSV-row references, and creates overlapping chunks.
- Generates embeddings through OpenRouter and persists documents, chunks, embeddings, and metadata in a local SQLite vector store.
- Retrieves similar chunks, grades every candidate with the configured LLM, calculates a context-quality score, and re-retrieves with a corrected query when needed.
- Refuses unsupported questions instead of generating a best guess.
- Shows source file, page or section, chunk number, embedding match, relevance verdict, correction status, and a full pipeline trace.

## Storage location

Everything created by this app lives under this project on `D:`:

```text
data/
  evidence_desk.db       # local vector store, metadata, and embeddings
  evidence_desk.log      # rotated, redacted operational log
.venv/                   # project virtual environment
.tmp/                    # local installation and test cache
```

No document copy, embedding, database, log, or temporary project artifact is intentionally written to `C:`. Do not place the virtual environment outside this workspace.

## Configure

1. Copy `.env.example` to `.env`.
2. Set `OPENROUTER_API_KEY` in `.env`.
3. Keep `.env` private. It is ignored by Git and the interface never displays its value.

The configured models are:

- Generation, grading, and query rewriting: `google/gemma-4-26b-a4b-it:free`
- Embeddings: `nvidia/llama-nemotron-embed-vl-1b-v2:free`

## Run locally on Windows

Prerequisites: Git and Python 3.11 or newer. From this project directory on
`D:`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\streamlit.exe run app.py
```

If `python` already resolves to Python 3.11 or newer, the first command can be
written as `python -m venv .venv`.

Open `http://localhost:8501`. Upload and index your documents from the Knowledge Base panel before asking a question.

## How grounded answers work

```text
upload → extract and clean → chunk → embed → local SQLite index
question → retrieve top-k → LLM relevance grading → context-quality check
weak context → LLM query rewrite → retrieve and grade again (bounded)
strong verified context → cited answer
insufficient context or provider failure → explicit refusal
```

The correction count, retrieval count, chunking, relevance threshold, and context-quality threshold can be configured in **Settings**. Change chunk settings before indexing documents, then re-upload affected filenames to replace their previous chunks and embeddings.

Changing the embedding model requires re-indexing every document. Evidence Desk records the model used for each document and blocks retrieval across incompatible vector spaces. Re-uploading the same filenames regenerates and replaces their vectors.

## Safety and operations

- The app sends only the current question, chunks being embedded, or retrieved candidate text to OpenRouter. The local SQLite database stays in this workspace.
- OpenRouter's free endpoint for the configured embedding model logs inputs for provider improvement. Do not index personal, confidential, or otherwise sensitive material with the free endpoint.
- Malformed grader output activates a conservative direct-term relevance fallback. Other API failures, missing keys, and rate limits result in a safe refusal or a helpful error message; they never produce an ungrounded answer.
- Free OpenRouter models can rate-limit several rapid questions. The pipeline labels these runs as provider interruptions; wait briefly before retrying.
- OpenRouter request retries are limited and error messages do not contain keys or raw API bodies.
- `data/evidence_desk.log` rotates locally and redacts common bearer-token formats.
- Deleting a document removes its associated chunks from the local index. Re-uploading the same filename replaces it.

## Tests

Run the complete test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The suite checks every supported ingestion route, normalization and overlap behavior, local index replacement and deletion, strong and weak retrieval flows, query correction, unsupported-answer rejection, and a Streamlit render smoke test.

## Deployment

This repository is deployment-ready for any Streamlit-compatible host. Configure the same `OPENROUTER_API_KEY` secret in the host and use:

```text
Main file: app.py
Install command: pip install -r requirements.txt
Run command: streamlit run app.py --server.headless true
```

For persistent document indexes, deploy to a host with a persistent volume mounted at the project `data/` directory. Ephemeral Streamlit hosts will reset the local SQLite knowledge base on each redeploy.

GitHub Actions runs the complete test suite on Python 3.11 for every push and
pull request. Local secrets, virtual environments, document uploads, databases,
and logs are excluded by `.gitignore`; never force-add those files.
