"""Graph RAG stage bindings."""

from __future__ import annotations

from typing import Any


def import_structured(service: Any, **payload: Any) -> dict[str, object]:
    return service.import_structured(**payload)


def import_csv(service: Any, **payload: Any) -> dict[str, object]:
    return service.import_csv(**payload)


def structured_table_no_segmentation(payload: dict[str, object]) -> dict[str, object]:
    return {"ok": True, "segments": [payload], "segmenter_id": "structured_table_no_segmentation"}


def extract_graph_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_extractor_llm",
        "message": "LLM graph extraction is not implemented yet.",
    }


def graph_node_edge_embedding_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_node_edge_embedding",
        "message": "Graph node and edge embeddings are not implemented yet.",
    }


def store_graph(service: Any, **payload: Any) -> dict[str, object]:
    return service.import_structured(**payload)


def browse_graph(service: Any, **payload: Any) -> dict[str, object] | None:
    node_id = str(payload.get("node_id") or "")
    return service.get_node_neighbors(node_id)


def search_graph_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_vector_retriever",
        "message": "Graph vector retrieval is not implemented yet.",
    }


def rerank_graph_passthrough(results: list[dict[str, object]]) -> list[dict[str, object]]:
    return results


def visualize_graph(service: Any, **payload: Any) -> dict[str, object] | None:
    node_id = str(payload.get("node_id") or "")
    if node_id:
        return service.get_node_neighbors(node_id)
    return service.list_nodes()


def graph_eval_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_basic_eval",
        "message": "Graph RAG eval is not implemented yet.",
    }
