"""Runtime configuration for the minimal RAG slice."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class RagRuntimeConfig:
    db_path: str
    raw_md_dir: str
    chunk_size: int
    chunk_overlap: int
    embedding_api_base: str | None
    embedding_api_key: str | None
    embedding_model: str | None
    embedding_timeout_seconds: float = 30.0

    @classmethod
    def from_env(cls) -> "RagRuntimeConfig":
        return cls(
            db_path=os.environ.get("VECCORE_RAG_DB_PATH", "data/sqlite/rag-demo.db"),
            raw_md_dir=os.environ.get("VECCORE_RAW_MD_DIR", "data/raw-md"),
            chunk_size=int(os.environ.get("VECCORE_CHUNK_SIZE", "1200")),
            chunk_overlap=int(os.environ.get("VECCORE_CHUNK_OVERLAP", "120")),
            embedding_api_base=os.environ.get("VECCORE_EMBEDDING_API_BASE"),
            embedding_api_key=os.environ.get("VECCORE_EMBEDDING_API_KEY"),
            embedding_model=os.environ.get("VECCORE_EMBEDDING_MODEL"),
            embedding_timeout_seconds=float(
                os.environ.get("VECCORE_EMBEDDING_TIMEOUT_SECONDS", "30")
            ),
        )

    @property
    def has_embedding_config(self) -> bool:
        return bool(
            self.embedding_api_base
            and self.embedding_api_key
            and self.embedding_model
        )
