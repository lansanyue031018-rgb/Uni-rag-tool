"""Graph RAG service facade."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from .config import GraphRagRuntimeConfig
from .store import SQLiteGraphRagStore


class GraphRagService:
    def __init__(self, store: SQLiteGraphRagStore) -> None:
        self.store = store

    def close(self) -> None:
        self.store.close()

    def health(self) -> dict[str, Any]:
        store_health = self.store.health()
        return {
            "status": "ok",
            "modules": {
                "store": {
                    "id": "graph_rag_store_sqlite",
                    "status": "experimental",
                    "db_path": store_health["db_path"],
                },
                "structured_importer": {
                    "id": "structured_graph_importer",
                    "status": "experimental",
                },
                "semantic_segmenter": {
                    "id": "graph_semantic_segmenter",
                    "status": "coming_soon",
                },
                "extractor": {
                    "id": "graph_extractor_llm",
                    "status": "coming_soon",
                },
                "retriever": {
                    "id": "graph_vector_retriever",
                    "status": "coming_soon",
                },
                "view": {
                    "id": "graph_knowledge_view",
                    "status": "coming_soon",
                },
            },
            "store": store_health,
            "message": (
                "Graph RAG Phase 1 supports structured import only; "
                "LLM extraction and graph vector retrieval are coming soon."
            ),
        }

    def import_structured(
        self,
        *,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        source: str = "structured_import",
    ) -> dict[str, Any]:
        if not nodes and not edges:
            raise ValueError("nodes or edges must be provided")
        return self.store.import_structured(nodes=nodes, edges=edges, source=source)

    def list_nodes(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        return self.store.list_nodes(limit=limit, offset=offset)

    def list_edges(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        return self.store.list_edges(limit=limit, offset=offset)


@lru_cache(maxsize=1)
def build_default_graph_rag_service() -> GraphRagService:
    config = GraphRagRuntimeConfig.from_env()
    return GraphRagService(SQLiteGraphRagStore(config.db_path))
