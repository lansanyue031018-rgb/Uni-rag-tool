"""Vector RAG stage bindings.

These wrappers keep the profile implementation paths concrete and small. The
existing RagService remains the runtime owner; pipeline profiles decide which
stage implementation should be used.
"""

from __future__ import annotations

from typing import Any


def ingest_message(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    payload.pop("import_type", None)
    return service.ingest_message(**payload)


def fixed_length_chunk(chunker: Any, text: str) -> list[Any]:
    return chunker.chunk_text(text)


def no_extraction_passthrough(content: str) -> dict[str, object]:
    return {"ok": True, "content": content, "extracted": None}


def embed_chunks(
    embedder: Any | None = None,
    texts: list[str] | None = None,
    *,
    service: Any | None = None,
    context: Any | None = None,
    action: str | None = None,
    **payload: Any,
) -> list[Any] | dict[str, object]:
    if action == "reindex" and service is not None:
        payload.pop("surface", None)
        return service.reindex_embeddings(**payload)
    if embedder is None:
        raise TypeError("embedder is required when action is not reindex")
    if texts is None:
        raise TypeError("texts are required when action is not reindex")
    return embedder.embed(texts)


def store_chunks(
    store: Any | None = None,
    *,
    service: Any | None = None,
    context: Any | None = None,
    action: str | None = None,
    **payload: Any,
) -> dict[str, object]:
    if action == "list" and service is not None:
        payload.pop("surface", None)
        return service.list_chunks(**payload)
    if store is None:
        raise TypeError("store is required when action is not list")
    return store.add_document_with_chunks(**payload)


def search_chunks(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    return service.search(**payload)


def rerank_passthrough(reranker: Any, results: list[dict[str, object]]) -> list[dict[str, object]]:
    return reranker.rerank(results)


def visualize_lineage(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    view = str(payload.pop("view", "combined"))
    if view == "chunks":
        return service.visualization_chunks(**payload)
    if view == "graph":
        return service.visualization_graph(**payload)
    return {
        "ok": True,
        "mode": "chunk_lineage",
        "list_view": service.visualization_chunks(**payload),
        "graph_view": service.visualization_graph(**payload),
    }


def run_basic_eval(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    action = str(payload.pop("action", "run"))
    if action == "queries":
        return service.list_eval_queries(**payload)
    if action == "runs":
        return service.list_eval_runs(**payload)
    return service.run_eval(**payload)
