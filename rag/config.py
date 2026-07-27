"""Central, validated configuration for Evidence Desk."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


CHAT_MODEL = "google/gemma-4-26b-a4b-it:free"
EMBEDDING_MODEL = "nvidia/llama-nemotron-embed-vl-1b-v2:free"


@dataclass(frozen=True)
class AppSettings:
    """Runtime configuration that is safe to show in the UI."""

    chunk_size: int = 360
    chunk_overlap: int = 60
    top_k: int = 6
    relevance_threshold: float = 0.58
    context_quality_threshold: float = 0.62
    correction_limit: int = 1

    def validated(self) -> "AppSettings":
        if not 120 <= self.chunk_size <= 1_500:
            raise ValueError("Chunk size must be between 120 and 1,500 words.")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("Chunk overlap must be smaller than the chunk size.")
        if not 1 <= self.top_k <= 20:
            raise ValueError("Top-k must be between 1 and 20.")
        if not 0.0 <= self.relevance_threshold <= 1.0:
            raise ValueError("Relevance threshold must be between 0 and 1.")
        if not 0.0 <= self.context_quality_threshold <= 1.0:
            raise ValueError("Context-quality threshold must be between 0 and 1.")
        if not 0 <= self.correction_limit <= 3:
            raise ValueError("Correction limit must be between 0 and 3.")
        return self


@dataclass(frozen=True)
class OpenRouterSettings:
    api_key: str | None
    chat_model: str = CHAT_MODEL
    embedding_model: str = EMBEDDING_MODEL
    site_url: str | None = None
    app_name: str = "Evidence Desk"

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())


def load_openrouter_settings() -> OpenRouterSettings:
    """Load environment variables without ever rendering their values."""

    load_dotenv(override=False)
    return OpenRouterSettings(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        chat_model=os.getenv("OPENROUTER_CHAT_MODEL", CHAT_MODEL),
        embedding_model=os.getenv("OPENROUTER_EMBEDDING_MODEL", EMBEDDING_MODEL),
        site_url=os.getenv("OPENROUTER_SITE_URL"),
        app_name=os.getenv("OPENROUTER_APP_NAME", "Evidence Desk"),
    )


def project_data_dir(project_root: Path) -> Path:
    """Create the persistent data location below the D: project workspace."""

    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir
