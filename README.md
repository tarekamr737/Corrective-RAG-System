# Evidence Desk

<img width="1920" height="1080" alt="Screenshot 2026-07-28 172048" src="https://github.com/user-attachments/assets/c097c80d-e26c-473d-bc5c-e0f7fd62f342" />

<img width="1920" height="1080" alt="Screenshot 2026-07-28 171740" src="https://github.com/user-attachments/assets/18cbc002-e416-4559-be8b-53614b03e338" />


**A transparent corrective-RAG workspace for grounded answers from private documents.**

Evidence Desk is a Streamlit application that turns uploaded documents into a
local, searchable knowledge base. Unlike a conventional document chatbot, it
grades retrieved evidence, corrects weak searches once, and refuses to answer
when the available context cannot support a reliable response.

The interface exposes the complete decision path—from retrieval and relevance
grading to query rewriting and final verification—so every answer can be
inspected rather than simply trusted.

## Why Evidence Desk

- **Evidence-gated answers** — generation only runs when retrieved context meets
  the configured quality threshold.
- **Corrective retrieval** — weak searches can be rewritten and attempted again
  within a strict correction limit.
- **Source-level transparency** — answers include document, page or section,
  chunk, similarity, and relevance details.
- **Safe refusal behavior** — unsupported questions and provider failures do not
  produce ungrounded answers.
- **Local persistence** — documents, vectors, metadata, and logs remain in a
  local SQLite-backed store under the project data directory.
- **Operational visibility** — the UI shows accepted and rejected evidence,
  active queries, correction status, latency, and provider diagnostics.

## How it works

```mermaid
flowchart LR
    A[Upload document] --> B[Extract and clean text]
    B --> C[Create overlapping chunks]
    C --> D[Generate embeddings]
    D --> E[(Local SQLite index)]

    Q[User question] --> R[Retrieve candidate chunks]
    E --> R
    R --> G[Grade each chunk]
    G --> V{Enough verified evidence?}
    V -- Yes --> N[Generate grounded answer]
    N --> S[Show answer, sources, and trace]
    V -- No --> W{Correction available?}
    W -- Yes --> X[Rewrite query once]
    X --> R
    W -- No --> F[Return evidence-insufficient response]
```

### Supported document formats

| Format | Extraction behavior |
|---|---|
| PDF | Preserves page references |
| DOCX | Preserves document sections |
| TXT | Normalizes and chunks plain text |
| CSV | Preserves row-level references |

Empty content, repeated short text, and common extraction noise are removed
before chunking. Re-uploading a filename replaces its existing document and
vectors.

## Technology and models

| Component | Implementation |
|---|---|
| Application | Python 3.11+, Streamlit |
| Vector storage | Local SQLite with cosine-similarity retrieval |
| LLM gateway | OpenRouter |
| Generation, grading, rewriting | `google/gemma-4-26b-a4b-it:free` |
| Embeddings | `nvidia/llama-nemotron-embed-vl-1b-v2:free` |
| Document extraction | `pypdf`, `python-docx`, standard CSV/text processing |
| Automated verification | Pytest and GitHub Actions |

## Quick start

### 1. Create the environment

Prerequisites: Git and Python 3.11 or newer. Keep the checkout and virtual
environment on a drive with sufficient free space. For this project, all local
artifacts are kept inside the repository on `D:`.

```powershell
git clone <your-repository-url>
Set-Location "<repository-directory>"
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `python` already resolves to Python 3.11 or newer, use
`python -m venv .venv` instead of `py -3.11 -m venv .venv`.

### 2. Configure OpenRouter

```powershell
Copy-Item .env.example .env
```

Open `.env` and set your key:

```dotenv
OPENROUTER_API_KEY=your_key_here
```

The remaining values in `.env.example` provide the configured model identifiers
and optional OpenRouter attribution headers. Restart the app after changing any
environment variable.

| Variable | Required | Purpose |
|---|---:|---|
| `OPENROUTER_API_KEY` | Yes | Authenticates embedding and chat requests |
| `OPENROUTER_CHAT_MODEL` | No | Overrides the generation, grading, and rewrite model |
| `OPENROUTER_EMBEDDING_MODEL` | No | Overrides the embedding model |
| `OPENROUTER_SITE_URL` | No | Supplies OpenRouter attribution metadata |
| `OPENROUTER_APP_NAME` | No | Supplies the application name to OpenRouter |
| `EVIDENCE_DESK_DATA_DIR` | No | Overrides the local database and log directory |

Never commit `.env`. It is excluded by the repository's `.gitignore`.

### 3. Run the application

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501), upload documents from the
Knowledge Base panel, wait for indexing to complete, and then ask a question.

## Using the workspace

1. Upload one or more supported documents.
2. Review the indexed document and chunk counts.
3. Ask a question that can be answered from those documents.
4. Inspect accepted and rejected evidence beneath the response.
5. Review the pipeline trace to see retrieval, grading, rewriting, and
   verification decisions.
6. Adjust retrieval and quality settings only when the evidence profile requires
   it.

Chunk size, overlap, retrieved-chunk count, relevance threshold, context-quality
threshold, and correction limit are configurable in the app. Change chunking
settings before indexing; re-upload affected files to regenerate their chunks.

> [!IMPORTANT]
> Changing the embedding model creates a different vector space. Evidence Desk
> records the model used for each document and blocks incompatible retrieval.
> Re-upload every document after changing `OPENROUTER_EMBEDDING_MODEL`.

## Project structure

```text
.
├── app.py                     # Streamlit entry point and interface
├── rag/
│   ├── config.py              # Validated runtime and provider settings
│   ├── documents.py           # Extraction, normalization, and chunking
│   ├── openrouter.py          # OpenRouter chat and embedding client
│   ├── pipeline.py            # Corrective-RAG orchestration
│   ├── vector_store.py        # SQLite persistence and retrieval
│   ├── models.py              # Shared data models
│   └── logging_utils.py       # Rotating, redacted application logging
├── tests/                     # Unit, pipeline, and Streamlit smoke tests
├── .streamlit/config.toml     # Server and theme configuration
├── .github/workflows/tests.yml # GitHub Actions quality gate
├── PRODUCT.md                 # Product requirements and success criteria
├── DESIGN.md                  # Interface and design specification
└── TASKS.md                   # Implementation progress
```

Runtime files are intentionally untracked:

```text
data/
  evidence_desk.db             # Documents, chunks, metadata, and vectors
  evidence_desk.log            # Rotating operational log
  uploads/                     # Local uploaded-document storage, when used
.venv/                         # Local Python environment
.tmp/                          # Local test and temporary artifacts
```

## Quality checks

Install development dependencies and run the complete local gate:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q app.py rag tests
```

The current suite contains 17 tests covering supported ingestion formats,
normalization and chunk overlap, index replacement and deletion, strong and weak
retrieval paths, query correction, malformed grader recovery, unsupported-answer
rejection, embedding-model compatibility, and Streamlit rendering.

GitHub Actions runs the same tests on Python 3.11 for every push and pull
request.

## Deployment

Evidence Desk can run on any Streamlit-compatible platform.

| Setting | Value |
|---|---|
| Main file | `app.py` |
| Install command | `pip install -r requirements.txt` |
| Run command | `streamlit run app.py --server.headless true` |
| Required secret | `OPENROUTER_API_KEY` |

Use a persistent volume for the `data/` directory if indexed documents must
survive restarts or redeployments. On an ephemeral host, the local knowledge base
will reset whenever the application filesystem is rebuilt.

## Privacy, safety, and limitations

- The database, metadata, embeddings, and logs stay in the configured local data
  directory; API requests still send the current question and relevant document
  text to OpenRouter.
- The configured free embedding endpoint may log inputs for provider improvement.
  Do not use it for personal, confidential, regulated, or otherwise sensitive
  material.
- Free models can be rate-limited. Evidence Desk reports these events as provider
  interruptions; wait briefly and retry rather than lowering evidence thresholds.
- OpenRouter retries are bounded, operational logs redact common bearer-token
  formats, and raw API bodies or keys are never shown in the interface.
- The application is designed for evidence-grounded document assistance, not as
  a substitute for professional medical, legal, financial, or safety advice.

