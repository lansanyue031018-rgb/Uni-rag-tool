"""Runtime configuration for Graph RAG."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class GraphRagRuntimeConfig:
    db_path: str

    @classmethod
    def from_env(cls) -> "GraphRagRuntimeConfig":
        return cls(
            db_path=os.environ.get("VECCORE_GRAPH_RAG_DB_PATH", "data/sqlite/graph-rag.db"),
        )
