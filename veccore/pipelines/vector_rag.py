"""Vector RAG stage bindings.

These wrappers keep the profile implementation paths concrete and small. The
existing RagService remains the runtime owner; pipeline profiles decide which
stage implementation should be used.
"""

from __future__ import annotations

from typing import Any


def ingest_message(service: Any, **payload: Any) -> dict[str, object]:
    return service.ingest_message(**payload)


def fixed_length_chunk(chunker: Any, text: str) -> list[Any]:
    return chunker.chunk_text(text)


def no_extraction_passthrough(content: str) -> dict[str, object]:
    return {"ok": True, "content": content, "extracted": None}


def embed_chunks(embedder: Any, texts: list[str]) -> list[Any]:
    return embedder.embed(texts)


def store_chunks(store: Any, **payload: Any) -> dict[str, object]:
    return store.add_document_with_chunks(**payload)


def search_chunks(service: Any, **payload: Any) -> dict[str, object]:
    return service.search(**payload)


def rerank_passthrough(reranker: Any, results: list[dict[str, object]]) -> list[dict[str, object]]:
    return reranker.rerank(results)


def visualize_lineage(service: Any, **payload: Any) -> dict[str, object]:
    return service.visualization_graph(**payload)


def run_basic_eval(service: Any, **payload: Any) -> dict[str, object]:
    return service.run_eval(**payload)
