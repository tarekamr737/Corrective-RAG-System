"""Evidence Desk, a transparent corrective RAG workspace built with Streamlit."""

from __future__ import annotations

import html
import os
from dataclasses import replace
from pathlib import Path

import streamlit as st

from rag.config import AppSettings, load_openrouter_settings, project_data_dir
from rag.documents import IngestionError, prepare_document
from rag.logging_utils import get_logger
from rag.models import DocumentRecord, GradedChunk, PipelineResult
from rag.openrouter import OpenRouterClient, OpenRouterError
from rag.pipeline import CorrectiveRAGPipeline, pipeline_snapshot
from rag.vector_store import LocalVectorStore


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("EVIDENCE_DESK_DATA_DIR") or project_data_dir(PROJECT_ROOT))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = DATA_DIR / "evidence_desk.db"
logger = get_logger(__name__)


st.set_page_config(page_title="Evidence Desk", page_icon="▣", layout="wide", initial_sidebar_state="expanded")


@st.cache_resource(show_spinner=False)
def get_store(database_path: str) -> LocalVectorStore:
    return LocalVectorStore(Path(database_path))


def get_settings() -> AppSettings:
    values = st.session_state.get("rag_settings")
    if not values:
        return AppSettings()
    return AppSettings(**values).validated()


def save_settings(settings: AppSettings) -> None:
    st.session_state.rag_settings = {
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "top_k": settings.top_k,
        "relevance_threshold": settings.relevance_threshold,
        "context_quality_threshold": settings.context_quality_threshold,
        "correction_limit": settings.correction_limit,
    }


def client() -> OpenRouterClient:
    return OpenRouterClient(load_openrouter_settings())


def icon_for(document: DocumentRecord) -> str:
    icons = {"PDF": "▤", "DOCX": "▧", "TXT": "▱", "CSV": "▦"}
    return icons.get(document.file_type, "▱")


def readable_size(size: int) -> str:
    if size < 1_024:
        return f"{size} B"
    if size < 1_024 * 1_024:
        return f"{size / 1_024:.1f} KB"
    return f"{size / (1_024 * 1_024):.1f} MB"


def class_for(accepted: bool) -> str:
    return "accepted" if accepted else "rejected"


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
          --ink: oklch(20% 0.025 257);
          --muted: oklch(48% 0.025 257);
          --line: oklch(90% 0.012 248);
          --canvas: oklch(98% 0.006 250);
          --panel: oklch(100% 0.004 250);
          --slate: oklch(22% 0.035 252);
          --blue: oklch(51% 0.18 254);
          --blue-strong: oklch(44% 0.19 254);
          --green: oklch(47% 0.13 157);
          --green-bg: oklch(96% 0.03 157);
          --amber: oklch(62% 0.15 73);
          --amber-bg: oklch(98% 0.035 83);
          --red: oklch(52% 0.18 28);
          --red-bg: oklch(97% 0.025 25);
        }
        .stApp { background: var(--canvas); color: var(--ink); }
        .block-container { max-width: 1580px; padding: 4.4rem 2rem 2.5rem; }
        [data-testid="stSidebar"] { background: var(--slate); min-width: 280px; }
        [data-testid="stSidebar"] > div:first-child { background: var(--slate); }
        [data-testid="stSidebar"] * { color: oklch(96% 0.008 250); }
        [data-testid="stSidebar"] .stCaption { color: oklch(79% 0.025 250) !important; }
        [data-testid="stSidebar"] [data-testid="stFileUploader"] { border: 1px dashed oklch(68% 0.055 252); border-radius: 0.55rem; padding: 0.55rem; background: oklch(26% 0.035 252); }
        [data-testid="stSidebar"] [data-testid="stFileUploader"] button { color: var(--blue-strong) !important; background: oklch(96% 0.008 250); }
        [data-testid="stSidebar"] [data-testid="stFileUploader"] button * { color: var(--blue-strong) !important; }
        [data-testid="stSidebar"] hr { border-color: oklch(36% 0.032 252); }
        [data-testid="stSidebar"] .stButton > button { width: 100%; }
        [data-testid="stSidebar"] .stRadio label { padding: 0.25rem 0; }
        h1, h2, h3 { color: var(--ink); letter-spacing: -0.018em; text-wrap: balance; }
        h1 { font-size: 1.75rem !important; }
        h2 { font-size: 1.2rem !important; }
        button, input, textarea, [role="button"] { border-radius: 0.5rem !important; }
        .stButton > button, [data-testid="stFormSubmitButton"] > button { min-height: 2.65rem; font-weight: 650; }
        .stButton > button:focus-visible, input:focus-visible, textarea:focus-visible, [role="button"]:focus-visible { outline: 3px solid oklch(58% 0.15 254 / 0.55) !important; outline-offset: 2px !important; }
        .topbar { display: flex; align-items: center; min-height: 3.75rem; margin: 0 0 1.4rem; padding: 0.3rem 0 0.45rem; border-bottom: 1px solid var(--line); gap: 1.1rem; }
        .topbar-title { font-size: 1.5rem; font-weight: 760; color: var(--ink); letter-spacing: -0.03em; line-height: 1.15; margin-right: 1.2rem; }
        .topbar-item { color: var(--muted); font-size: 0.87rem; white-space: nowrap; }
        .topbar-label { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.70rem; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); margin-right: 0.35rem; }
        .topbar-spacer { flex: 1; }
        .document-row { display: grid; grid-template-columns: 1.4rem minmax(0, 1fr) auto; gap: 0.55rem; padding: 0.68rem 0; border-bottom: 1px solid oklch(34% 0.025 252); align-items: start; }
        .document-icon { color: oklch(77% 0.06 252); font-size: 1.15rem; line-height: 1.2; }
        .document-name { font-size: 0.88rem; font-weight: 620; line-height: 1.25; overflow-wrap: anywhere; }
        .document-meta { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.68rem; color: oklch(74% 0.025 250); margin-top: 0.25rem; }
        .document-status { font-size: 0.68rem; color: oklch(76% 0.09 160); padding-top: 0.12rem; }
        .question-panel, .answer-panel { background: var(--panel); border: 1px solid var(--line); border-radius: 0.55rem; padding: 1.05rem 1.15rem; }
        .question-panel { margin-bottom: 1rem; }
        .panel-kicker { display: flex; align-items: center; justify-content: space-between; color: var(--muted); font-family: ui-monospace, SFMono-Regular, Consolas, monospace; text-transform: uppercase; letter-spacing: 0.055em; font-size: 0.7rem; margin-bottom: 0.6rem; }
        .question-text { font-size: 1rem; line-height: 1.55; }
        .correction-banner { display: grid; grid-template-columns: 1.5rem 1fr auto; gap: 0.65rem; align-items: start; background: var(--amber-bg); border: 1px solid oklch(78% 0.13 80); padding: 0.82rem 1rem; border-radius: 0.55rem; margin: 0 0 1rem; }
        .correction-title { font-weight: 720; color: oklch(49% 0.13 72); }
        .correction-copy { color: oklch(43% 0.06 72); font-size: 0.84rem; margin-top: 0.18rem; }
        .verified-label, .unanswered-label { display: inline-flex; align-items: center; gap: 0.38rem; font-weight: 720; margin-bottom: 0.75rem; }
        .verified-label { color: var(--green); }
        .unanswered-label { color: var(--red); }
        .answer-copy { font-size: 1rem; line-height: 1.7; max-width: 74ch; }
        .source-head { display: flex; align-items: baseline; justify-content: space-between; margin: 1.25rem 0 0.25rem; }
        .source-row { display: grid; grid-template-columns: 1.9rem minmax(0, 1.6fr) minmax(9rem, 1fr) 6rem; gap: 0.75rem; align-items: center; padding: 0.75rem 0.1rem; border-top: 1px solid var(--line); }
        .source-number { width: 1.45rem; height: 1.45rem; display: grid; place-items: center; border: 1px solid oklch(74% 0.02 250); border-radius: 0.25rem; color: var(--muted); font-size: 0.75rem; font-variant-numeric: tabular-nums; }
        .source-file { font-weight: 650; font-size: 0.88rem; overflow-wrap: anywhere; }
        .source-chunk { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.7rem; color: var(--muted); margin-top: 0.15rem; }
        .source-verdict { font-size: 0.8rem; font-weight: 700; }
        .source-verdict.accepted { color: var(--green); }
        .source-verdict.rejected { color: var(--red); }
        .source-why { font-size: 0.72rem; color: var(--muted); margin-top: 0.14rem; }
        .source-match { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.76rem; color: var(--muted); text-align: right; }
        .st-key-pipeline-rail { border-left: 1px solid var(--line); padding-left: 1.35rem; min-height: 39rem; }
        .pipeline-heading { display: flex; align-items: center; justify-content: space-between; margin: 0.12rem 0 0.7rem; }
        .pipeline-title { font-size: 1.12rem; font-weight: 760; }
        .pipeline-step { position: relative; display: grid; grid-template-columns: 1.8rem 1fr; gap: 0.65rem; padding: 1rem 0 1.1rem; border-top: 1px solid var(--line); }
        .pipeline-step::before { content: ''; position: absolute; width: 1px; background: var(--line); left: 0.88rem; top: 2.95rem; bottom: -1.1rem; }
        .pipeline-step:last-child::before { display: none; }
        .pipeline-number { width: 1.55rem; height: 1.55rem; border-radius: 50%; display: grid; place-items: center; color: white; background: var(--green); font-weight: 700; font-size: 0.76rem; z-index: 1; }
        .pipeline-number.warning { background: var(--amber); }
        .pipeline-number.muted { background: oklch(70% 0.02 250); }
        .pipeline-step-name { font-size: 0.93rem; font-weight: 750; }
        .pipeline-status { display: inline-block; margin-left: 0.35rem; padding: 0.12rem 0.35rem; background: var(--green-bg); color: var(--green); border-radius: 999px; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.62rem; letter-spacing: 0.04em; }
        .pipeline-status.warning { background: var(--amber-bg); color: oklch(50% 0.13 72); }
        .pipeline-detail { font-size: 0.80rem; color: var(--muted); margin-top: 0.46rem; line-height: 1.5; }
        .pipeline-metric { display: flex; justify-content: space-between; gap: 1rem; font-size: 0.78rem; margin-top: 0.38rem; color: var(--ink); }
        .pipeline-footer { border-top: 1px solid var(--line); margin-top: 0.5rem; padding-top: 1rem; color: var(--muted); font-size: 0.78rem; }
        .empty-state { border: 1px dashed oklch(75% 0.035 252); border-radius: 0.6rem; background: oklch(99% 0.004 250); padding: 3rem 1.4rem; text-align: center; }
        .empty-glyph { color: var(--blue); font-size: 2.1rem; line-height: 1; }
        .small-mono { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; color: var(--muted); font-size: 0.72rem; }
        [data-testid="stTextArea"] textarea { min-height: 4rem; border: 1px solid oklch(69% 0.045 252); box-shadow: none; }
        [data-testid="stTextArea"] textarea:focus { border-color: var(--blue); box-shadow: 0 0 0 2px oklch(62% 0.13 254 / 0.2); }
        [data-testid="stExpander"] { border: 1px solid var(--line); background: var(--panel); border-radius: 0.5rem; }
        [data-testid="stAlert"] { border-radius: 0.5rem; }
        @media (max-width: 900px) {
          .block-container { padding: 4.15rem 1rem 1rem; }
          .topbar { display: block; min-height: 3rem; overflow: hidden; padding: 0.45rem 0; }
          .topbar-title { font-size: 1.28rem; margin-right: 0; }
          .topbar-item, .topbar-spacer { display: none; }
          .st-key-pipeline-rail { border-left: 0; border-top: 1px solid var(--line); padding: 1.2rem 0 0; min-height: 0; margin-top: 1.5rem; }
          .source-row { grid-template-columns: 1.7rem 1fr; }
          .source-verdict, .source-match { grid-column: 2; text-align: left; }
          [data-testid="stSidebar"] { min-width: min(82vw, 300px); }
        }
        @media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_topbar(openrouter_configured: bool, chat_model: str) -> None:
    model_status = chat_model.rsplit("/", 1)[-1].removesuffix(":free") if openrouter_configured else "API key needed"
    st.markdown(
        f"""
        <div class="topbar">
          <div class="topbar-title">Evidence Desk</div>
          <div class="topbar-item"><span class="topbar-label">Session</span>local workspace</div>
          <div class="topbar-item"><span class="topbar-label">Model</span>{html.escape(model_status)}</div>
          <div class="topbar-item"><span class="topbar-label">Retrieval</span>corrective</div>
          <div class="topbar-spacer"></div>
          <div class="topbar-item">Grounded answers only</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(store: LocalVectorStore, settings: AppSettings, api_ready: bool) -> str:
    documents = store.list_documents()
    with st.sidebar:
        st.markdown("# Evidence Desk")
        st.caption("CORRECTIVE RETRIEVAL WORKSPACE")
        st.divider()
        st.markdown("### Knowledge Base")
        if api_ready:
            st.caption("● OPENROUTER CONNECTED")
        else:
            st.caption("○ OPENROUTER KEY REQUIRED")
        uploaded = st.file_uploader(
            "Upload documents",
            type=["pdf", "docx", "txt", "csv"],
            accept_multiple_files=True,
            help="PDF, DOCX, TXT, and CSV files are cleaned, chunked, embedded, and stored in this D: workspace.",
        )
        if uploaded and st.button("Index uploaded documents", type="primary", use_container_width=True):
            index_uploads(uploaded, store, settings, api_ready)
            documents = store.list_documents()
        if not documents:
            st.caption("No indexed documents yet.")
        else:
            st.caption(f"{len(documents)} indexed document{'s' if len(documents) != 1 else ''}")
            for document in documents[:12]:
                st.markdown(
                    f"""
                    <div class="document-row">
                      <div class="document-icon">{icon_for(document)}</div>
                      <div><div class="document-name">{html.escape(document.filename)}</div>
                      <div class="document-meta">{html.escape(document.file_type)} · {document.chunk_count} chunk{'s' if document.chunk_count != 1 else ''} · {readable_size(document.byte_size)}</div></div>
                      <div class="document-status">INDEXED</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            if len(documents) > 12:
                st.caption(f"Plus {len(documents) - 12} more. Open Knowledge base to manage all files.")
        st.divider()
        view = st.radio(
            "Workspace view",
            ["Chat", "Knowledge base", "Settings"],
            index=["Chat", "Knowledge base", "Settings"].index(st.session_state.get("view", "Chat")),
            label_visibility="collapsed",
        )
        st.caption("All document text, embeddings, and metadata are stored locally under data/ on D:.")
        return view


def index_uploads(uploaded_files: list[object], store: LocalVectorStore, settings: AppSettings, api_ready: bool) -> None:
    if not api_ready:
        st.error("OpenRouter is not configured. Add OPENROUTER_API_KEY to .env, restart the app, then index documents.")
        return
    api = client()
    progress = st.progress(0, text="Preparing documents for indexing…")
    indexed = 0
    errors: list[str] = []
    total = len(uploaded_files)
    for position, upload in enumerate(uploaded_files, start=1):
        try:
            prepared = prepare_document(upload.name, upload.getvalue(), settings.chunk_size, settings.chunk_overlap)
            prepared = replace(
                prepared,
                metadata={**prepared.metadata, "embedding_model": api.settings.embedding_model},
            )
            progress.progress((position - 0.5) / total, text=f"Embedding {upload.name} ({len(prepared.chunks)} chunks)…")
            vectors = api.embed_texts([chunk.text for chunk in prepared.chunks], input_type="search_document")
            record = store.replace_document(prepared, vectors)
            indexed += 1
            st.toast(f"Indexed {record.filename}: {record.chunk_count} chunks", icon=":material/check_circle:")
        except (IngestionError, OpenRouterError, ValueError) as exc:
            errors.append(f"{upload.name}: {exc}")
            logger.warning("Document indexing failed for %s: %s", upload.name, type(exc).__name__)
        finally:
            progress.progress(position / total, text=f"Processed {position} of {total} document{'s' if total != 1 else ''}…")
    progress.empty()
    if indexed:
        st.success(f"Indexed {indexed} document{'s' if indexed != 1 else ''}. Re-uploading a filename replaces its previous index.")
    for error in errors:
        st.error(error)


def render_question(result: PipelineResult) -> None:
    st.markdown(
        f"""
        <section class="question-panel" aria-label="Question">
          <div class="panel-kicker"><span>You</span><span>current session</span></div>
          <div class="question-text">{html.escape(result.question)}</div>
        </section>
        """,
        unsafe_allow_html=True,
    )
    if result.correction_triggered and result.rewritten_query:
        st.markdown(
            f"""
            <section class="correction-banner" aria-label="Query correction triggered">
              <div aria-hidden="true">△</div>
              <div><div class="correction-title">Query corrected</div>
              <div class="correction-copy">Original: “{html.escape(result.original_query)}” &nbsp;→&nbsp; Corrected: “{html.escape(result.rewritten_query)}”</div></div>
              <div class="small-mono">ATTEMPT {len(result.attempts)}</div>
            </section>
            """,
            unsafe_allow_html=True,
        )


def render_source_rows(grades: list[GradedChunk]) -> None:
    if not grades:
        return
    st.markdown('<div class="source-head"><h3>Sources</h3><span class="small-mono">EVIDENCE REVIEW</span></div>', unsafe_allow_html=True)
    for number, grade in enumerate(grades, start=1):
        chunk = grade.chunk
        verdict = "✓ VERIFIED CONTEXT" if grade.accepted else "⊗ NOT SUPPORTED"
        extra = f"PAGE {chunk.page}" if chunk.page else (chunk.section or "SOURCE TEXT")
        st.markdown(
            f"""
            <div class="source-row">
              <div class="source-number">{number}</div>
              <div><div class="source-file">{html.escape(chunk.filename)}</div><div class="source-chunk">CHUNK {chunk.chunk_index + 1:02d} · {html.escape(str(extra))}</div></div>
              <div><div class="source-verdict {class_for(grade.accepted)}">{verdict}</div><div class="source-why">{html.escape(grade.rationale)}</div></div>
              <div class="source-match">{chunk.similarity:.2f} MATCH</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with st.expander("Inspect accepted and rejected evidence", expanded=False):
        for grade in grades:
            source = grade.chunk
            st.markdown(
                f"**{source.filename} · chunk {source.chunk_index + 1}**  \n"
                f"`{source.similarity:.2f} match` · `grade {grade.grade_score:.2f}` · "
                f"`{'accepted' if grade.accepted else 'rejected'}`\n\n{source.text}"
            )


def render_answer(result: PipelineResult) -> None:
    render_question(result)
    label = "✓ Verified answer" if result.answered else "⊗ Evidence insufficient"
    label_class = "verified-label" if result.answered else "unanswered-label"
    with st.container(border=True):
        st.markdown(f'<div class="{label_class}">{label}</div>', unsafe_allow_html=True)
        st.markdown(result.answer)
    visible_grades = result.accepted_chunks + result.rejected_chunks
    render_source_rows(visible_grades)
    with st.expander("View retrieval and correction diagnostics", expanded=False):
        st.json(pipeline_snapshot(result), expanded=False)
        if result.diagnostics.get("provider_error"):
            st.warning(result.diagnostics["provider_error"])


def pipeline_step(number: int, name: str, status: str, body: str, warning: bool = False) -> str:
    number_class = "warning" if warning else ""
    status_class = "warning" if warning else ""
    return f"""
      <section class="pipeline-step">
        <div class="pipeline-number {number_class}">{number}</div>
        <div><div class="pipeline-step-name">{name}<span class="pipeline-status {status_class}">{status}</span></div>{body}</div>
      </section>
    """


def render_pipeline(result: PipelineResult | None) -> None:
    with st.container(key="pipeline-rail"):
        st.markdown('<div class="pipeline-heading"><div class="pipeline-title">Pipeline</div><span class="small-mono">TRACE</span></div>', unsafe_allow_html=True)
        if result is None:
            body = '<div class="pipeline-detail">The evidence trace will appear after you ask a question.</div>'
            st.markdown(pipeline_step(1, "Retrieve", "READY", body, warning=False), unsafe_allow_html=True)
            st.markdown(pipeline_step(2, "Grade", "WAITING", body, warning=False), unsafe_allow_html=True)
            st.markdown(pipeline_step(3, "Rewrite", "IF NEEDED", body, warning=True), unsafe_allow_html=True)
            st.markdown(pipeline_step(4, "Verify", "GUARDED", body, warning=False), unsafe_allow_html=True)
            return

        first_attempt = result.attempts[0] if result.attempts else None
        provider_error = str(result.diagnostics.get("provider_error", "")).strip()
        provider_interrupted = bool(provider_error and not first_attempt)
        retrieved = len(first_attempt.candidates) if first_attempt else 0
        accepted = len(result.accepted_chunks)
        rejected = len(result.rejected_chunks)
        retrieve_status = "INTERRUPTED" if provider_interrupted else "COMPLETED" if first_attempt else "BLOCKED"
        retrieve_body = (
            '<div class="pipeline-detail">The provider interrupted the request before retrieval could complete.</div>'
            if provider_interrupted
            else f"<div class=\"pipeline-detail\">Retrieved {retrieved} candidate chunk{'s' if retrieved != 1 else ''} from the local knowledge base.</div>"
        )
        st.markdown(
            pipeline_step(
                1,
                "Retrieve",
                retrieve_status,
                retrieve_body,
                warning=provider_interrupted,
            ),
            unsafe_allow_html=True,
        )
        grade_status = "NOT RUN" if provider_interrupted else "COMPLETED" if first_attempt else "BLOCKED"
        grade_detail = (
            "Evidence grading did not run because the provider request was interrupted."
            if provider_interrupted
            else "Each retrieved chunk was checked for direct relevance."
        )
        st.markdown(
            pipeline_step(
                2,
                "Grade",
                grade_status,
                f'<div class="pipeline-detail">{grade_detail}</div><div class="pipeline-metric"><span>Accepted</span><strong>{accepted}</strong></div><div class="pipeline-metric"><span>Rejected</span><strong>{rejected}</strong></div><div class="pipeline-metric"><span>Context quality</span><strong>{result.context_quality:.2f}</strong></div>',
                warning=provider_interrupted,
            ),
            unsafe_allow_html=True,
        )
        if result.correction_triggered:
            rewrite_status = "APPLIED"
            rewrite_body = (
                '<div class="pipeline-detail">Original query was refined for retrieval precision.</div>'
                f'<div class="pipeline-detail small-mono">{html.escape(result.rewritten_query or "")}</div>'
            )
        elif result.answered:
            rewrite_status = "NOT NEEDED"
            rewrite_body = '<div class="pipeline-detail">The initial retrieval met the configured evidence threshold.</div>'
        else:
            rewrite_status = "NOT APPLIED"
            rewrite_body = '<div class="pipeline-detail">No usable query correction was applied before the pipeline stopped.</div>'
        st.markdown(pipeline_step(3, "Rewrite", rewrite_status, rewrite_body, warning=result.correction_triggered), unsafe_allow_html=True)
        verify_status = "COMPLETED" if result.answered else "INTERRUPTED" if provider_interrupted else "REJECTED"
        verify_body = (
            '<div class="pipeline-detail">Answer is grounded in verified context only.</div>'
            if result.answered
            else '<div class="pipeline-detail">Verification could not run because the provider request was interrupted.</div>'
            if provider_interrupted
            else '<div class="pipeline-detail">Evidence did not meet the answer threshold. No unsupported answer was generated.</div>'
        )
        st.markdown(pipeline_step(4, "Verify", verify_status, verify_body, warning=not result.answered), unsafe_allow_html=True)
        latency = result.diagnostics.get("latency_seconds", "–")
        outcome = "completed" if result.answered else "interrupted safely" if provider_interrupted else "stopped safely"
        st.markdown(f"<div class=\"pipeline-footer\">Pipeline {outcome} · {latency}s</div>", unsafe_allow_html=True)


def render_empty_chat(has_documents: bool, api_ready: bool) -> None:
    title = "Ask a question from your documents" if has_documents else "Build your evidence base first"
    if not has_documents:
        message = "Upload PDF, DOCX, TXT, or CSV files in the Knowledge Base. Evidence Desk will clean, chunk, and index them locally."
    elif not api_ready:
        message = "Add OPENROUTER_API_KEY to .env, restart the app, then ask a question. Your key is never shown in the interface."
    else:
        message = "Every response is checked against retrieved chunks. If evidence is weak, the query is corrected once before the system decides whether it can answer."
    st.markdown(
        f'<section class="empty-state"><div class="empty-glyph">⌁</div><h2>{title}</h2><p>{message}</p><span class="small-mono">RETRIEVE → GRADE → REWRITE → VERIFY</span></section>',
        unsafe_allow_html=True,
    )


def render_chat(store: LocalVectorStore, settings: AppSettings, api_ready: bool) -> None:
    latest = st.session_state.get("latest_result")
    main_column, pipeline_column = st.columns([3.15, 1.25], gap="large")
    with main_column:
        if latest:
            render_answer(latest)
        else:
            render_empty_chat(store.document_count() > 0, api_ready)
        ready_for_question = bool(store.document_count() and api_ready)
        with st.form("question-composer", clear_on_submit=True):
            question = st.text_area(
                "Ask a question about your documents",
                placeholder="Ask a question about your documents…",
                label_visibility="collapsed",
                disabled=not ready_for_question,
            )
            submitted = st.form_submit_button("Send question", type="primary", disabled=not ready_for_question, width="stretch")
        if submitted:
            try:
                with st.spinner("Retrieving, grading, and verifying evidence…"):
                    result = CorrectiveRAGPipeline(store, client(), settings).ask(question)
                    st.session_state.latest_result = result
                    st.session_state.history.append(result)
            except (ValueError, OpenRouterError) as exc:
                st.error(str(exc))
            else:
                st.rerun()
        if not api_ready:
            st.caption("Add `OPENROUTER_API_KEY` to `.env` and restart the app before indexing or querying.")
    with pipeline_column:
        render_pipeline(latest)


def render_knowledge_base(store: LocalVectorStore) -> None:
    st.header("Knowledge base")
    st.caption("Inspect or delete the locally persisted document index. Re-uploading the same filename replaces it.")
    documents = store.list_documents()
    if not documents:
        render_empty_chat(False, client().configured)
        return
    for document in documents:
        left, middle, right = st.columns([3.5, 1.4, 0.85], vertical_alignment="center")
        with left:
            st.markdown(f"**{document.filename}**  \n`{document.file_type}` · {document.chunk_count} chunks · {readable_size(document.byte_size)}")
        with middle:
            st.caption(f"Indexed {document.indexed_at.astimezone().strftime('%Y-%m-%d %H:%M')}")
        with right:
            if st.button("Delete", key=f"delete-{document.document_id}", type="secondary", width="stretch"):
                store.delete_document(document.document_id)
                if st.session_state.get("latest_result"):
                    st.session_state.latest_result = None
                st.toast(f"Deleted {document.filename} from the local index.", icon=":material/check_circle:")
                st.rerun()
        st.divider()


def render_settings(settings: AppSettings) -> None:
    st.header("Retrieval settings")
    st.caption("Changes apply to the next upload or question. Existing embeddings are retained until documents are re-indexed.")
    with st.form("retrieval-settings"):
        left, right = st.columns(2, gap="large")
        with left:
            chunk_size = st.slider("Chunk size, words", min_value=120, max_value=1_500, value=settings.chunk_size, step=20)
            chunk_overlap = st.slider("Chunk overlap, words", min_value=0, max_value=max(0, chunk_size - 20), value=min(settings.chunk_overlap, max(0, chunk_size - 20)), step=10)
            top_k = st.slider("Retrieved chunks", min_value=1, max_value=20, value=settings.top_k)
        with right:
            relevance_threshold = st.slider("Relevance threshold", min_value=0.30, max_value=0.90, value=settings.relevance_threshold, step=0.01)
            context_quality_threshold = st.slider("Context-quality threshold", min_value=0.30, max_value=0.90, value=settings.context_quality_threshold, step=0.01)
            correction_limit = st.slider("Correction limit", min_value=0, max_value=3, value=settings.correction_limit)
        submitted = st.form_submit_button("Save retrieval settings", type="primary")
        if submitted:
            try:
                updated = AppSettings(
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    top_k=top_k,
                    relevance_threshold=relevance_threshold,
                    context_quality_threshold=context_quality_threshold,
                    correction_limit=correction_limit,
                ).validated()
                save_settings(updated)
                st.success("Retrieval settings saved. Re-index documents if you changed chunking.")
            except ValueError as exc:
                st.error(str(exc))
    router = load_openrouter_settings()
    st.divider()
    st.subheader("Model configuration")
    st.markdown(f"**Generation, grading, and correction:** `{router.chat_model}`  \n**Embeddings:** `{router.embedding_model}`")
    if router.configured:
        st.success("OpenRouter key detected. The key value is never displayed or persisted by the app.")
    else:
        st.warning("OpenRouter key not found. Copy .env.example to .env, set OPENROUTER_API_KEY, and restart the app.")


def initialize_session() -> None:
    st.session_state.setdefault("history", [])
    st.session_state.setdefault("view", "Chat")
    st.session_state.setdefault("latest_result", None)
    st.session_state.setdefault("rag_settings", {})


def main() -> None:
    initialize_session()
    inject_styles()
    store = get_store(str(DATABASE_PATH))
    settings = get_settings()
    router_client = client()
    api_ready = router_client.configured
    render_topbar(api_ready, router_client.settings.chat_model)
    view = render_sidebar(store, settings, api_ready)
    st.session_state.view = view
    if view == "Chat":
        render_chat(store, settings, api_ready)
    elif view == "Knowledge base":
        render_knowledge_base(store)
    else:
        render_settings(settings)


if __name__ == "__main__":
    main()
